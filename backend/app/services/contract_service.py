"""Contract CRUD service with quota enforcement and versioning."""

from __future__ import annotations

import hashlib
import logging
import uuid
from datetime import datetime, timezone
from typing import List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError, NotFoundError, QuotaExceededError
from app.models.contract import Contract, ContractStatus
from app.models.organization import Organization
from app.models.user import User
from app.schemas.contract import ContractCreate, ContractUpdate
from app.utils.azure_blob import upload_file
from app.workers.ocr_tasks import extract_contract_clauses

logger = logging.getLogger(__name__)

ALLOWED_MIME_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "image/tiff",
    "image/png",
    "image/jpeg",
}

MAX_FILE_SIZE_BYTES = 200 * 1024 * 1024  # 200 MB


class ContractService:
    """Handles contract upload, retrieval, update, and deletion."""

    def __init__(self, db: AsyncSession) -> None:
        """Initialise with a database session.

        Args:
            db: Async SQLAlchemy session.
        """
        self.db = db

    async def _check_quota(self, org: Organization) -> None:
        """Verify the organisation has not exceeded its contract quota.

        Args:
            org: Organisation to check.

        Raises:
            QuotaExceededError: If the current count meets or exceeds the quota.
        """
        result = await self.db.execute(
            select(func.count(Contract.id)).where(
                Contract.org_id == org.id,
                Contract.is_deleted.is_(False),
            )
        )
        current = result.scalar_one()
        if current >= org.contract_quota:
            raise QuotaExceededError(current=current, limit=org.contract_quota)

    async def upload_contract(
        self,
        file_data: bytes,
        filename: str,
        content_type: str,
        metadata: ContractCreate,
        user: User,
    ) -> Contract:
        """Upload a contract file and trigger OCR processing.

        Args:
            file_data: Raw file bytes.
            filename: Original filename for storage naming.
            content_type: MIME type of the file.
            metadata: Contract metadata from the upload form.
            user: The uploading user.

        Returns:
            Newly created Contract ORM object.

        Raises:
            ForbiddenError: If the MIME type is not permitted.
            QuotaExceededError: If the org's quota is exceeded.
        """
        if len(file_data) > MAX_FILE_SIZE_BYTES:
            from app.core.exceptions import ValidationError
            raise ValidationError(
                f"File too large: {len(file_data)} bytes (max {MAX_FILE_SIZE_BYTES})"
            )

        if content_type not in ALLOWED_MIME_TYPES:
            from app.core.exceptions import ValidationError
            raise ValidationError(
                f"Unsupported file type: {content_type}. "
                f"Allowed: {', '.join(ALLOWED_MIME_TYPES)}"
            )

        # Load org for quota check
        result = await self.db.execute(
            select(Organization).where(Organization.id == user.org_id)
        )
        org = result.scalar_one_or_none()
        if not org:
            raise ForbiddenError("Organisation not found")

        await self._check_quota(org)

        # Compute SHA-256 hash for dedup
        sha256 = hashlib.sha256(file_data).hexdigest()

        # Upload to Azure Blob
        blob_name = f"{user.org_id}/{uuid.uuid4()}/{filename}"
        blob_url = await upload_file(file_data, blob_name, content_type)

        # Create DB record
        contract = Contract(
            org_id=user.org_id,
            title=metadata.title,
            vendor_name=metadata.vendor_name,
            contract_type=metadata.contract_type,
            effective_date=metadata.effective_date,
            expiry_date=metadata.expiry_date,
            departments=metadata.departments,
            status=ContractStatus.UPLOADED,
            blob_url=blob_url,
            file_size_bytes=len(file_data),
            sha256_hash=sha256,
            current_version=1,
            uploaded_by=user.id,
        )
        self.db.add(contract)
        await self.db.flush()
        await self.db.refresh(contract)

        # OCR task is queued by the caller via BackgroundTasks or Celery
        logger.info("Contract %s created, OCR will be queued by endpoint", contract.id)

        return contract

    async def get_contract(
        self, contract_id: uuid.UUID, org_id: uuid.UUID
    ) -> Contract:
        """Retrieve a single contract by ID with org scoping.

        Args:
            contract_id: Contract UUID.
            org_id: Organisation UUID (for access control).

        Returns:
            Contract ORM object.

        Raises:
            NotFoundError: If the contract is not found or belongs to another org.
        """
        result = await self.db.execute(
            select(Contract).where(
                Contract.id == contract_id,
                Contract.org_id == org_id,
                Contract.is_deleted.is_(False),
            )
        )
        contract = result.scalar_one_or_none()
        if not contract:
            raise NotFoundError("Contract", str(contract_id))
        return contract

    async def list_contracts(
        self,
        org_id: uuid.UUID,
        page: int = 1,
        page_size: int = 20,
        status_filter: Optional[str] = None,
    ) -> Tuple[List[Contract], int]:
        """List contracts for an organisation with optional status filtering.

        Args:
            org_id: Organisation UUID.
            page: 1-based page number.
            page_size: Number of records per page.
            status_filter: Optional status string to filter by.

        Returns:
            Tuple of (contract list, total count).
        """
        query = select(Contract).where(
            Contract.org_id == org_id,
            Contract.is_deleted.is_(False),
        )
        if status_filter:
            query = query.where(Contract.status == status_filter)

        count_q = select(func.count()).select_from(query.subquery())
        total = (await self.db.execute(count_q)).scalar_one()

        query = (
            query.order_by(Contract.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = (await self.db.execute(query)).scalars().all()
        return list(items), total

    async def update_contract(
        self,
        contract_id: uuid.UUID,
        org_id: uuid.UUID,
        updates: ContractUpdate,
    ) -> Contract:
        """Update contract metadata.

        Args:
            contract_id: Contract UUID.
            org_id: Organisation UUID (for access control).
            updates: Fields to update.

        Returns:
            Updated Contract ORM object.

        Raises:
            NotFoundError: If the contract does not exist.
        """
        contract = await self.get_contract(contract_id, org_id)
        for field, value in updates.model_dump(exclude_none=True).items():
            setattr(contract, field, value)
        await self.db.flush()
        await self.db.refresh(contract)
        return contract

    async def soft_delete(
        self, contract_id: uuid.UUID, org_id: uuid.UUID
    ) -> None:
        """Soft-delete a contract (30-day recovery window).

        Args:
            contract_id: Contract UUID.
            org_id: Organisation UUID.

        Raises:
            NotFoundError: If the contract does not exist.
        """
        contract = await self.get_contract(contract_id, org_id)
        contract.is_deleted = True
        contract.deleted_at = datetime.now(timezone.utc)
        contract.status = ContractStatus.DELETED
        await self.db.flush()
        logger.info("Soft-deleted contract %s", contract_id)
