"""Voice query and text RAG query tests."""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.billing import VoiceQuery
from app.models.contract import Contract
from app.models.organization import Organization
from app.models.user import User


async def _seed_contract(db: AsyncSession, org: Organization, user: User) -> Contract:
    c = Contract(
        org_id=org.id,
        title="Query Test Contract",
        blob_url="https://example.com/query.pdf",
        sha256_hash="b" * 64,
        file_size_bytes=1024,
        uploaded_by=user.id,
    )
    db.add(c)
    await db.flush()
    return c


class TestVoiceQueryService:
    """Unit tests for VoiceQueryService."""

    @pytest.mark.asyncio
    async def test_text_query_returns_answer(
        self, db_session: AsyncSession, test_org: Organization, test_user: User
    ) -> None:
        """text_query returns an answer string."""
        from app.services.voice_query_service import VoiceQueryService

        contract = await _seed_contract(db_session, test_org, test_user)
        service = VoiceQueryService(db_session)

        mock_answer = {"answer": "The liability cap is $5 million.", "citations": []}

        with (
            patch(
                "app.services.voice_query_service.embed_text",
                new=AsyncMock(return_value=[0.1] * 1536),
            ),
            patch(
                "app.services.voice_query_service.query_similar",
                new=AsyncMock(return_value=[]),
            ),
            patch(
                "app.services.voice_query_service.synthesize_rag_answer",
                new=AsyncMock(return_value=mock_answer),
            ),
        ):
            result = await service.text_query(
                contract_id=contract.id,
                org_id=test_org.id,
                query="What is the liability cap?",
            )

        assert result["answer"] == "The liability cap is $5 million."

    @pytest.mark.asyncio
    async def test_text_query_no_context_returns_graceful_message(
        self, db_session: AsyncSession, test_org: Organization, test_user: User
    ) -> None:
        """text_query with no retrieved context returns a graceful no-results answer."""
        from app.services.voice_query_service import VoiceQueryService

        contract = await _seed_contract(db_session, test_org, test_user)
        service = VoiceQueryService(db_session)

        no_results = {"answer": "No relevant clauses found.", "citations": []}

        with (
            patch(
                "app.services.voice_query_service.embed_text",
                new=AsyncMock(return_value=[0.0] * 1536),
            ),
            patch(
                "app.services.voice_query_service.query_similar",
                new=AsyncMock(return_value=[]),
            ),
            patch(
                "app.services.voice_query_service.synthesize_rag_answer",
                new=AsyncMock(return_value=no_results),
            ),
        ):
            result = await service.text_query(
                contract_id=contract.id,
                org_id=test_org.id,
                query="What is the governing law?",
            )

        assert "answer" in result

    @pytest.mark.asyncio
    async def test_voice_query_transcribes_and_persists(
        self, db_session: AsyncSession, test_org: Organization, test_user: User
    ) -> None:
        """voice_query transcribes audio and persists a VoiceQuery record."""
        from app.services.voice_query_service import VoiceQueryService
        from sqlalchemy import select

        contract = await _seed_contract(db_session, test_org, test_user)
        service = VoiceQueryService(db_session)

        fake_audio = b"\xFF\xFB" + b"\x00" * 100  # fake MP3 bytes
        mock_answer = {
            "answer": "The termination clause requires 30 days notice.",
            "citations": [{"text": "Section 12.3 — Termination."}],
        }

        with (
            patch(
                "app.services.voice_query_service.transcribe_audio",
                new=AsyncMock(return_value="What is the termination notice period?"),
            ),
            patch(
                "app.services.voice_query_service.embed_text",
                new=AsyncMock(return_value=[0.5] * 1536),
            ),
            patch(
                "app.services.voice_query_service.query_similar",
                new=AsyncMock(return_value=[]),
            ),
            patch(
                "app.services.voice_query_service.synthesize_rag_answer",
                new=AsyncMock(return_value=mock_answer),
            ),
            patch(
                "app.services.voice_query_service.upload_file",
                new=AsyncMock(return_value="https://blob.example.com/audio.mp3"),
            ),
        ):
            result = await service.voice_query(
                contract_id=contract.id,
                org_id=test_org.id,
                user_id=test_user.id,
                audio_data=fake_audio,
                filename="question.mp3",
            )

        assert result["transcription"] == "What is the termination notice period?"
        assert "answer" in result

        # Verify persisted
        vq_result = await db_session.execute(
            select(VoiceQuery).where(VoiceQuery.contract_id == contract.id)
        )
        vq = vq_result.scalar_one_or_none()
        assert vq is not None
        assert vq.transcription == "What is the termination notice period?"


class TestQueryEndpoints:
    """HTTP-level tests for /contracts/{id}/query endpoints."""

    @pytest.mark.asyncio
    async def test_text_query_returns_200(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_org: Organization,
        test_user: User,
    ) -> None:
        """POST /contracts/{id}/query returns 200 with answer."""
        contract = await _seed_contract(db_session, test_org, test_user)
        mock_answer = {"answer": "The governing law is New York.", "citations": []}

        with (
            patch(
                "app.services.voice_query_service.embed_text",
                new=AsyncMock(return_value=[0.1] * 1536),
            ),
            patch(
                "app.services.voice_query_service.query_similar",
                new=AsyncMock(return_value=[]),
            ),
            patch(
                "app.services.voice_query_service.synthesize_rag_answer",
                new=AsyncMock(return_value=mock_answer),
            ),
        ):
            response = await client.post(
                f"/api/v1/contracts/{contract.id}/query",
                json={"query": "What is the governing law?"},
            )

        assert response.status_code == 200
        assert "answer" in response.json()

    @pytest.mark.asyncio
    async def test_text_query_nonexistent_contract(
        self, client: AsyncClient
    ) -> None:
        """POST /contracts/{unknown_id}/query returns 404."""
        with (
            patch(
                "app.services.voice_query_service.embed_text",
                new=AsyncMock(return_value=[0.0] * 1536),
            ),
            patch(
                "app.services.voice_query_service.query_similar",
                new=AsyncMock(return_value=[]),
            ),
            patch(
                "app.services.voice_query_service.synthesize_rag_answer",
                new=AsyncMock(return_value={"answer": "N/A", "citations": []}),
            ),
        ):
            response = await client.post(
                f"/api/v1/contracts/{uuid.uuid4()}/query",
                json={"query": "Any clause?"},
            )
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_query_history_empty(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_org: Organization,
        test_user: User,
    ) -> None:
        """GET /contracts/{id}/query/history returns empty list."""
        contract = await _seed_contract(db_session, test_org, test_user)
        response = await client.get(
            f"/api/v1/contracts/{contract.id}/query/history"
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 0
        assert data["items"] == []

    @pytest.mark.asyncio
    async def test_query_history_after_voice_query(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_org: Organization,
        test_user: User,
    ) -> None:
        """GET /query/history returns seeded voice query records."""
        contract = await _seed_contract(db_session, test_org, test_user)

        # Seed a VoiceQuery directly
        vq = VoiceQuery(
            contract_id=contract.id,
            user_id=test_user.id,
            transcription="What are the payment terms?",
            answer="Payment is due net-30.",
            citations=[],
        )
        db_session.add(vq)
        await db_session.flush()

        response = await client.get(
            f"/api/v1/contracts/{contract.id}/query/history"
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["items"][0]["transcription"] == "What are the payment terms?"
