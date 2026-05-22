"""Contract query API endpoints (text and voice RAG)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db
from app.models.user import User
from app.schemas.query import QueryAnswerOut, TextQueryRequest, VoiceQueryHistoryOut
from app.services.voice_query_service import VoiceQueryService

router = APIRouter()


@router.post("/{contract_id}/query", response_model=QueryAnswerOut)
async def text_query(
    contract_id: uuid.UUID,
    payload: TextQueryRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> QueryAnswerOut:
    """Answer a natural language text query about a contract using RAG.

    Embeds the query, searches Pinecone for relevant clauses, and
    synthesises an answer using GPT-4.1 Mini with citations.
    """
    from sqlalchemy import select
    from app.models.contract import Contract
    from app.core.exceptions import NotFoundError

    result = await db.execute(
        select(Contract).where(
            Contract.id == contract_id,
            Contract.org_id == current_user.org_id,
            Contract.is_deleted.is_(False),
        )
    )
    if not result.scalar_one_or_none():
        raise NotFoundError("Contract", str(contract_id))

    service = VoiceQueryService(db)
    result2 = await service.text_query(
        query=payload.query,
        contract_id=contract_id,
        user_id=current_user.id,
        top_k=payload.top_k,
    )
    return QueryAnswerOut(**result2)


@router.post("/{contract_id}/query/voice", response_model=QueryAnswerOut)
async def voice_query(
    contract_id: uuid.UUID,
    audio: UploadFile = File(...),
    top_k: int = Form(default=5),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> QueryAnswerOut:
    """Answer a voice query about a contract.

    Accepts an audio file (WebM, WAV, MP3), transcribes with Whisper v3 Large
    via DeepInfra, then runs the same RAG pipeline as the text query endpoint.
    """
    audio_data = await audio.read()
    filename = audio.filename or "audio.webm"

    service = VoiceQueryService(db)
    result = await service.voice_query(
        audio_data=audio_data,
        filename=filename,
        contract_id=contract_id,
        user_id=current_user.id,
        top_k=top_k,
    )
    return QueryAnswerOut(**result)


@router.get("/{contract_id}/query/history", response_model=VoiceQueryHistoryOut)
async def get_voice_query_history(
    contract_id: uuid.UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> VoiceQueryHistoryOut:
    """Retrieve voice query history for a contract."""
    from sqlalchemy import func, select
    from app.models.billing import VoiceQuery

    query = select(VoiceQuery).where(
        VoiceQuery.contract_id == contract_id,
        VoiceQuery.user_id == current_user.id,
    )
    total = (
        await db.execute(select(func.count()).select_from(query.subquery()))
    ).scalar_one()

    query = (
        query.order_by(VoiceQuery.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = (await db.execute(query)).scalars().all()
    return VoiceQueryHistoryOut(items=list(items), total=total)
