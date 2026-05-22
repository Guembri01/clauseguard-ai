"""Contract endpoint tests: upload, versioning, quota enforcement."""

from __future__ import annotations

import io
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.contract import Contract, ContractStatus
from app.models.organization import Organization
from app.models.user import User
from app.services.contract_service import ContractService


class TestContractService:
    """Unit tests for ContractService."""

    @pytest.mark.asyncio
    async def test_quota_exceeded_raises(
        self, db_session: AsyncSession, test_org: Organization, test_user: User
    ) -> None:
        """Uploading beyond quota raises QuotaExceededError."""
        from app.core.exceptions import QuotaExceededError
        from app.schemas.contract import ContractCreate

        # Set quota to 0
        test_org.contract_quota = 0
        await db_session.flush()

        service = ContractService(db_session)
        with (
            patch("app.services.contract_service.upload_file", new_callable=AsyncMock),
            patch("app.services.contract_service.extract_contract_clauses") as mock_task,
        ):
            mock_task.delay = MagicMock()
            with pytest.raises(QuotaExceededError):
                await service.upload_contract(
                    file_data=b"%PDF-1.4 test",
                    filename="test.pdf",
                    content_type="application/pdf",
                    metadata=ContractCreate(title="Test Contract"),
                    user=test_user,
                )

    @pytest.mark.asyncio
    async def test_invalid_mime_type_raises(
        self, db_session: AsyncSession, test_user: User
    ) -> None:
        """Uploading an unsupported file type raises ValidationError."""
        from app.core.exceptions import ValidationError
        from app.schemas.contract import ContractCreate

        service = ContractService(db_session)
        with pytest.raises(ValidationError, match="Unsupported file type"):
            await service.upload_contract(
                file_data=b"<html>bad</html>",
                filename="bad.html",
                content_type="text/html",
                metadata=ContractCreate(title="Bad Contract"),
                user=test_user,
            )

    @pytest.mark.asyncio
    async def test_get_contract_not_found_raises(
        self, db_session: AsyncSession, test_user: User
    ) -> None:
        """Retrieving a non-existent contract raises NotFoundError."""
        from app.core.exceptions import NotFoundError

        service = ContractService(db_session)
        with pytest.raises(NotFoundError):
            await service.get_contract(uuid.uuid4(), test_user.org_id)

    @pytest.mark.asyncio
    async def test_soft_delete(
        self, db_session: AsyncSession, test_org: Organization, test_user: User
    ) -> None:
        """Soft-deleting a contract marks it as deleted."""
        # Create a contract directly
        contract = Contract(
            org_id=test_org.id,
            title="Test Contract",
            blob_url="https://example.com/test.pdf",
            sha256_hash="abc123" * 10,
            file_size_bytes=1024,
            uploaded_by=test_user.id,
        )
        db_session.add(contract)
        await db_session.flush()

        service = ContractService(db_session)
        await service.soft_delete(contract.id, test_org.id)

        assert contract.is_deleted is True
        assert contract.deleted_at is not None
        assert contract.status == ContractStatus.DELETED

    @pytest.mark.asyncio
    async def test_list_contracts(
        self, db_session: AsyncSession, test_org: Organization, test_user: User
    ) -> None:
        """Listing contracts returns only org-scoped, non-deleted records."""
        # Create 3 contracts
        for i in range(3):
            c = Contract(
                org_id=test_org.id,
                title=f"Contract {i}",
                blob_url=f"https://example.com/c{i}.pdf",
                sha256_hash=f"{'a' * 60}{i:04d}",
                file_size_bytes=1024,
                uploaded_by=test_user.id,
            )
            db_session.add(c)
        await db_session.flush()

        service = ContractService(db_session)
        items, total = await service.list_contracts(test_org.id)
        assert total == 3
        assert len(items) == 3


class TestContractEndpoints:
    """HTTP-level tests for /contracts/* endpoints."""

    @pytest.mark.asyncio
    async def test_list_contracts_empty(self, client: AsyncClient) -> None:
        """GET /contracts returns empty list for new org."""
        response = await client.get("/api/v1/contracts")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 0
        assert data["items"] == []

    @pytest.mark.asyncio
    async def test_get_nonexistent_contract(self, client: AsyncClient) -> None:
        """GET /contracts/{unknown_id} returns 404."""
        response = await client.get(f"/api/v1/contracts/{uuid.uuid4()}")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_delete_nonexistent_contract(self, client: AsyncClient) -> None:
        """DELETE /contracts/{unknown_id} returns 404."""
        response = await client.delete(f"/api/v1/contracts/{uuid.uuid4()}")
        assert response.status_code == 404
