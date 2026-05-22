"""Contracts CRUD API endpoints."""

from __future__ import annotations

import os
import pathlib
import uuid
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db
from app.models.user import User
from app.schemas.contract import ContractCreate, ContractListOut, ContractOut, ContractUpdate
from app.services.contract_service import ContractService

router = APIRouter()


@router.get("", response_model=ContractListOut)
async def list_contracts(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ContractListOut:
    """List contracts for the authenticated user's organisation."""
    service = ContractService(db)
    items, total = await service.list_contracts(
        org_id=current_user.org_id,
        page=page,
        page_size=page_size,
        status_filter=status_filter,
    )
    return ContractListOut(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        has_next=(page * page_size) < total,
    )


@router.post("", response_model=ContractOut, status_code=status.HTTP_201_CREATED)
async def upload_contract(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    title: str = Form(...),
    vendor_name: Optional[str] = Form(default=None),
    contract_type: str = Form(default="other"),
    effective_date: Optional[str] = Form(default=None),
    expiry_date: Optional[str] = Form(default=None),
    departments: Optional[str] = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ContractOut:
    """Upload a new contract file (PDF, DOCX, TIFF, PNG, max 200MB).

    Triggers OCR processing asynchronously via Celery.
    """
    from datetime import date

    file_data = await file.read()
    content_type = file.content_type or "application/octet-stream"
    filename = file.filename or "upload"

    # Parse dates — raise 422 for bad ISO format
    eff_date = None
    exp_date = None
    try:
        if effective_date:
            eff_date = date.fromisoformat(effective_date)
        if expiry_date:
            exp_date = date.fromisoformat(expiry_date)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    try:
        metadata = ContractCreate(
            title=title,
            vendor_name=vendor_name,
            contract_type=contract_type,
            effective_date=eff_date,
            expiry_date=exp_date,
            departments=departments,
        )
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    service = ContractService(db)
    contract = await service.upload_contract(
        file_data=file_data,
        filename=filename,
        content_type=content_type,
        metadata=metadata,
        user=current_user,
    )

    # Process contract in background (no Celery/Redis required in dev)
    from app.workers.ocr_tasks import _extract_contract_clauses_async
    background_tasks.add_task(_extract_contract_clauses_async, str(contract.id))

    return contract


@router.get("/{contract_id}", response_model=ContractOut)
async def get_contract(
    contract_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ContractOut:
    """Retrieve a single contract by ID."""
    service = ContractService(db)
    return await service.get_contract(contract_id, current_user.org_id)


@router.patch("/{contract_id}", response_model=ContractOut)
async def update_contract(
    contract_id: uuid.UUID,
    updates: ContractUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ContractOut:
    """Update contract metadata (title, vendor, dates, etc.)."""
    service = ContractService(db)
    return await service.update_contract(contract_id, current_user.org_id, updates)


@router.post("/{contract_id}/reprocess", status_code=status.HTTP_202_ACCEPTED)
async def reprocess_contract(
    contract_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Re-trigger OCR processing for an existing contract (dev/admin use)."""
    service = ContractService(db)
    contract = await service.get_contract(contract_id, current_user.org_id)
    from app.workers.ocr_tasks import _extract_contract_clauses_async
    background_tasks.add_task(_extract_contract_clauses_async, str(contract.id))
    return {"message": "Reprocessing started", "contract_id": str(contract_id)}


@router.get("/{contract_id}/file")
async def get_contract_file(
    contract_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Stream the contract PDF file from local storage or Azure Blob."""
    from app.config import settings

    service = ContractService(db)
    contract = await service.get_contract(contract_id, current_user.org_id)

    blob_url: str = contract.blob_url or ""

    # Dev fallback: local:// URLs point to LOCAL_BLOB_DIR/<container>/<blob_name>
    if blob_url.startswith("local://"):
        # local://clauseguard-contracts/<org_id>/<uuid>/<filename>
        # Strip scheme: clauseguard-contracts/<org_id>/<uuid>/<filename>
        without_scheme = blob_url[len("local://"):]
        # First segment is container name, rest is blob path
        parts = without_scheme.split("/", 1)
        blob_name = parts[1] if len(parts) > 1 else without_scheme
        local_blob_dir = pathlib.Path(os.getenv("LOCAL_BLOB_DIR", "/tmp/clauseguard_blobs"))
        local_path = local_blob_dir / blob_name
        if local_path.exists():
            def iter_local_file():
                with open(local_path, "rb") as f:
                    yield from f
            return StreamingResponse(
                iter_local_file(),
                media_type="application/pdf",
                headers={"Content-Disposition": "inline"},
            )
        raise HTTPException(status_code=404, detail="Contract file not found on local storage")

    # Azure Blob: proxy it to avoid CORS issues
    if blob_url.startswith("http"):
        import httpx
        async with httpx.AsyncClient() as client:
            resp = await client.get(blob_url, timeout=30)
            if resp.status_code != 200:
                raise HTTPException(status_code=502, detail="Failed to fetch contract file from storage")
            return StreamingResponse(
                resp.aiter_bytes(),
                media_type="application/pdf",
                headers={"Content-Disposition": "inline"},
            )

    raise HTTPException(status_code=404, detail="Contract has no associated file")


@router.delete("/{contract_id}", status_code=status.HTTP_200_OK)
async def delete_contract(
    contract_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Soft-delete a contract (30-day recovery window)."""
    service = ContractService(db)
    await service.soft_delete(contract_id, current_user.org_id)
    return {"message": "Contract deleted", "contract_id": str(contract_id)}
