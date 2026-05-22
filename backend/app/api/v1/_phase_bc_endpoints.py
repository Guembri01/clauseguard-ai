"""Phase A + B + C endpoints for project_02_clauseguard_ai (side-loaded onto contracts.router)."""
from __future__ import annotations

import os
import tempfile
import uuid
from typing import Optional

from fastapi import Depends, File, HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.contracts import router  # mounted at /api/v1/contracts
from app.core.dependencies import get_current_user, get_db
from app.models import (
    Contract, ContractClause, JurisdictionRule, User, VoiceContractReview,
)
from app.services.contract_review_pdf_service import (
    render_contract_review_pdf, safe_pdf_filename,
)
from app.services.contract_voice_analyzer import ContractVoiceAnalyzer
from app.services.whisper_service import WhisperService


_ALLOWED_AUDIO_EXT = {".wav", ".mp3", ".m4a", ".mp4", ".webm", ".ogg", ".flac"}


def _validate_audio_filename(filename: str) -> str:
    if not filename:
        raise HTTPException(status_code=400, detail="Missing filename")
    ext = os.path.splitext(filename)[1].lower()
    if ext not in _ALLOWED_AUDIO_EXT:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported audio type {ext!r}. Allowed: {sorted(_ALLOWED_AUDIO_EXT)}",
        )
    return ext


@router.post("/{contract_id}/voice-review", status_code=201)
async def upload_voice_contract_review(
    contract_id: uuid.UUID,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    c_q = await db.execute(select(Contract).where(Contract.id == contract_id))
    contract = c_q.scalar_one_or_none()
    if not contract:
        raise HTTPException(status_code=404, detail="Contract not found")

    ext = _validate_audio_filename(file.filename or "")
    audio_bytes = await file.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Empty audio file")

    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
        tmp.write(audio_bytes)
        tmp_path = tmp.name
    try:
        result = await WhisperService().transcribe_audio(tmp_path)
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass

    if "error" in result:
        raise HTTPException(status_code=502, detail=result["error"])

    transcript = result.get("transcript", "") or ""
    review = VoiceContractReview(
        contract_id=contract_id,
        attorney_id=current_user.id,
        voice_file_url=f"blob://clauseguard-reviews/{file.filename}",
        voice_transcript=transcript,
        transcript_status="completed" if transcript else "failed",
        provider=result.get("provider"),
        model=result.get("model"),
    )
    db.add(review)
    await db.commit()
    await db.refresh(review)
    return {
        "id": str(review.id),
        "contract_id": str(review.contract_id),
        "transcript": review.voice_transcript,
        "provider": review.provider,
        "model": review.model,
    }


async def _gather_contract_audit(contract_id: uuid.UUID, db: AsyncSession):
    c_q = await db.execute(select(Contract).where(Contract.id == contract_id))
    contract = c_q.scalar_one_or_none()
    if not contract:
        raise HTTPException(status_code=404, detail="Contract not found")

    cl_q = await db.execute(select(ContractClause).where(ContractClause.contract_id == contract_id))
    clauses = cl_q.scalars().all()
    clause_dicts = [
        {
            "id": str(cl.id),
            "clause_type": cl.clause_type.value if hasattr(cl.clause_type, "value") else str(cl.clause_type),
            "clause_text": cl.clause_text,
            "page_number": cl.page_number,
        }
        for cl in clauses
    ]

    jr_q = await db.execute(select(JurisdictionRule))
    rules = jr_q.scalars().all()
    rule_dicts = [{"id": str(r.id)} for r in rules]

    rev_q = await db.execute(
        select(VoiceContractReview)
        .where(VoiceContractReview.contract_id == contract_id)
        .order_by(VoiceContractReview.created_at.desc())
    )
    review = rev_q.scalars().first()
    transcript = (review.voice_transcript if review else "") or ""

    contract_dict = {
        "id": str(contract.id),
        "title": contract.title,
        "vendor_name": contract.vendor_name,
        "contract_type": contract.contract_type.value if hasattr(contract.contract_type, "value") else str(contract.contract_type),
        "status": contract.status.value if hasattr(contract.status, "value") else str(contract.status),
    }

    analyzer = ContractVoiceAnalyzer()
    result = await analyzer.analyze(transcript, contract_dict, clause_dicts, rule_dicts)
    return contract, contract_dict, clause_dicts, rule_dicts, transcript, result


@router.post("/{contract_id}/voice-audit")
async def voice_contract_audit(
    contract_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    contract, contract_dict, clauses, rules, transcript, result = await _gather_contract_audit(contract_id, db)
    return {
        "status": "completed" if transcript else "no_transcript",
        "mode": result.get("mode"),
        "contract_id": str(contract_id),
        "transcript_excerpt": (transcript or "")[:500],
        "clauses_checked": len(clauses),
        "jurisdiction_rules_checked": len(rules),
        "voice_clauses": result.get("voice_clauses", {}),
        "voice_amounts": result.get("voice_amounts", []),
        "ambiguity_calls": result.get("ambiguity_calls", []),
        "undisclosed_clauses": result.get("undisclosed_clauses", []),
        "missing_standard_clauses": result.get("missing_standard_clauses", []),
        "jurisdiction_conflict": result.get("jurisdiction_conflict"),
        "liability_cap_concern": result.get("liability_cap_concern"),
        "decision": result.get("decision"),
        "talking_points": result.get("talking_points", []),
    }


@router.get("/{contract_id}/review-brief.pdf")
async def contract_review_brief_pdf(
    contract_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    contract, contract_dict, clauses, rules, transcript, result = await _gather_contract_audit(contract_id, db)
    pdf_bytes = render_contract_review_pdf(
        contract=contract_dict,
        transcript=transcript or None,
        voice_clauses=result.get("voice_clauses", {}),
        voice_amounts=result.get("voice_amounts", []),
        ambiguity_calls=result.get("ambiguity_calls", []),
        undisclosed_clauses=result.get("undisclosed_clauses", []),
        missing_standard_clauses=result.get("missing_standard_clauses", []),
        jurisdiction_conflict=result.get("jurisdiction_conflict"),
        liability_cap_concern=result.get("liability_cap_concern"),
        decision=result.get("decision", "unspecified"),
        extracted_clauses=clauses,
        talking_points=result.get("talking_points", []),
        generated_by=getattr(current_user, "email", None) or str(current_user.id),
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{safe_pdf_filename(contract.title)}"',
            "X-ClauseGuard-Decision": str(result.get("decision", "unspecified")),
            "X-ClauseGuard-MissingClauses": str(len(result.get("missing_standard_clauses", []))),
            "X-ClauseGuard-Jurisdiction": "true" if result.get("jurisdiction_conflict") else "false",
            "X-ClauseGuard-Liability": "true" if result.get("liability_cap_concern") else "false",
            "X-ClauseGuard-Mode": result.get("mode", "unknown"),
        },
    )
