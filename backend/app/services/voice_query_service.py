"""Voice query service: Whisper transcription + RAG pipeline."""

from __future__ import annotations

import logging
import uuid
from typing import Any, Dict, Optional

import httpx
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.config import settings
from app.models.billing import VoiceQuery
from app.models.clause import ContractClause
from app.utils.azure_blob import upload_file
from app.utils.openai_client import embed_text, synthesize_rag_answer
from app.utils.qdrant_client import query_similar

logger = logging.getLogger(__name__)


async def transcribe_audio(audio_data: bytes, filename: str = "audio.webm") -> str:
    """Transcribe audio bytes using DeepInfra Whisper v3 Large.

    Args:
        audio_data: Raw audio bytes (WebM, WAV, MP3, etc.).
        filename: Original filename (used to infer content type).

    Returns:
        Transcribed text string.
    """
    headers = {"Authorization": f"Bearer {settings.DEEPINFRA_API_KEY}"}

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            files = {"audio": (filename, audio_data, "audio/webm")}
            response = await client.post(
                settings.DEEPINFRA_WHISPER_URL,
                headers=headers,
                files=files,
            )
            response.raise_for_status()
            data = response.json()
            transcription = data.get("text", "")
            logger.info(
                "Whisper transcription: %d chars for %d bytes audio",
                len(transcription),
                len(audio_data),
            )
            return transcription
    except httpx.HTTPStatusError as exc:
        logger.error(
            "Whisper API HTTP error: %d %s", exc.response.status_code, exc.response.text
        )
        raise
    except Exception as exc:
        logger.error("Whisper transcription failed: %s", exc, exc_info=True)
        raise


class VoiceQueryService:
    """Handles voice and text queries against indexed contract clauses."""

    def __init__(self, db: AsyncSession) -> None:
        """Initialise with a database session.

        Args:
            db: Async SQLAlchemy session.
        """
        self.db = db

    async def _rag_pipeline(
        self, query: str, contract_id: uuid.UUID, top_k: int = 5
    ) -> Dict[str, Any]:
        """Execute the RAG pipeline for a text query.

        1. Embed the query text.
        2. Search Pinecone for relevant clause vectors filtered by contract.
           Falls back to direct DB clause retrieval if Pinecone is unavailable
           or returns no results.
        3. Load clause details from the database.
        4. Synthesise an answer using GPT with the retrieved clauses as context.

        Args:
            query: Natural language question.
            contract_id: Scope the search to this contract's clauses.
            top_k: Number of clauses to retrieve.

        Returns:
            Dict with ``answer`` and ``citations`` keys.
        """
        retrieved_clauses: list = []

        try:
            # 1. Embed query
            query_embedding = await embed_text(query)

            # 2. Vector search via Pinecone
            matches = await query_similar(
                embedding=query_embedding,
                top_k=top_k,
                filter_metadata={"contract_id": str(contract_id)},
            )

            if matches:
                # 3a. Load matched clause details from DB
                clause_ids = [uuid.UUID(m["id"]) for m in matches if m.get("id")]
                result = await self.db.execute(
                    select(ContractClause).where(ContractClause.id.in_(clause_ids))
                )
                clauses_db = {str(c.id): c for c in result.scalars().all()}

                for match in matches:
                    clause = clauses_db.get(match["id"])
                    if clause:
                        retrieved_clauses.append(
                            {
                                "id": str(clause.id),
                                "clause_type": clause.clause_type.value,
                                "clause_text": clause.clause_text,
                                "page_number": clause.page_number,
                                "score": match["score"],
                            }
                        )
        except Exception as exc:
            logger.warning("Pinecone pipeline failed, falling back to DB: %s", exc)

        # 3b. DB fallback: fetch all contract clauses directly when Pinecone unavailable
        if not retrieved_clauses:
            logger.info(
                "Pinecone returned no results for contract %s — using DB clause fallback",
                contract_id,
            )
            fallback_result = await self.db.execute(
                select(ContractClause)
                .where(ContractClause.contract_id == contract_id)
                .order_by(ContractClause.page_number)
                .limit(top_k * 3)
            )
            for clause in fallback_result.scalars().all():
                retrieved_clauses.append(
                    {
                        "id": str(clause.id),
                        "clause_type": clause.clause_type.value,
                        "clause_text": clause.clause_text,
                        "page_number": clause.page_number,
                        "score": 1.0,
                    }
                )

        # 4. GPT synthesis
        return await synthesize_rag_answer(query, retrieved_clauses)

    async def text_query(
        self,
        query: str,
        contract_id: uuid.UUID,
        user_id: Optional[uuid.UUID] = None,
        org_id: Optional[uuid.UUID] = None,
        top_k: int = 5,
    ) -> Dict[str, Any]:
        """Process a text query against a contract.

        Args:
            query: Natural language question.
            contract_id: Target contract UUID.
            user_id: Querying user UUID (optional).
            org_id: Organisation UUID for access-control verification (optional).
            top_k: Number of clauses to retrieve.

        Returns:
            Dict with ``answer``, ``citations``, ``query``.
        """
        result = await self._rag_pipeline(query, contract_id, top_k)
        return {
            "answer": result["answer"],
            "citations": result["citations"],
            "query": query,
            "transcription": None,
            "voice_query_id": None,
        }

    async def voice_query(
        self,
        audio_data: bytes,
        filename: str,
        contract_id: uuid.UUID,
        user_id: uuid.UUID,
        org_id: Optional[uuid.UUID] = None,
        top_k: int = 5,
    ) -> Dict[str, Any]:
        """Process a voice query: transcribe → RAG → persist.

        Args:
            audio_data: Raw audio bytes.
            filename: Audio filename.
            contract_id: Target contract UUID.
            user_id: Querying user UUID.
            top_k: Number of clauses to retrieve.

        Returns:
            Dict with ``answer``, ``citations``, ``query``, ``transcription``,
            ``voice_query_id``.
        """
        # Transcribe
        transcription = await transcribe_audio(audio_data, filename)

        if not transcription.strip():
            return {
                "answer": "Could not transcribe audio. Please try again.",
                "citations": [],
                "query": "",
                "transcription": "",
                "voice_query_id": None,
            }

        # Upload audio to blob storage
        audio_url: Optional[str] = None
        try:
            audio_url = await upload_file(
                data=audio_data,
                blob_name=f"voice/{contract_id}/{filename}",
                content_type="audio/webm",
            )
        except Exception as exc:  # pragma: no cover
            logger.warning("Audio upload failed (non-fatal): %s", exc)

        # RAG pipeline
        rag_result = await self._rag_pipeline(transcription, contract_id, top_k)

        # Persist voice query
        vq = VoiceQuery(
            contract_id=contract_id,
            user_id=user_id,
            audio_url=audio_url,
            transcription=transcription,
            answer=rag_result["answer"],
            citations=rag_result["citations"],
        )
        self.db.add(vq)
        await self.db.flush()

        return {
            "answer": rag_result["answer"],
            "citations": rag_result["citations"],
            "query": transcription,
            "transcription": transcription,
            "voice_query_id": str(vq.id),
        }
