"""Jurisdiction service and endpoint tests."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.jurisdiction import Jurisdiction, JurisdictionRule
from app.services.jurisdiction_service import JurisdictionService


class TestJurisdictionService:
    """Unit tests for JurisdictionService."""

    @pytest.mark.asyncio
    async def test_list_jurisdictions_empty(self, db_session: AsyncSession) -> None:
        """Listing jurisdictions in an empty DB returns empty list."""
        service = JurisdictionService(db_session)
        items, total = await service.list_jurisdictions()
        assert total == 0
        assert items == []

    @pytest.mark.asyncio
    async def test_list_jurisdictions_with_data(self, db_session: AsyncSession) -> None:
        """Listing active jurisdictions returns only active ones."""
        active = Jurisdiction(name="GDPR", region="EU", version="1.0", is_active=True)
        inactive = Jurisdiction(name="OLD_REG", region="US", version="1.0", is_active=False)
        db_session.add(active)
        db_session.add(inactive)
        await db_session.flush()

        service = JurisdictionService(db_session)
        items, total = await service.list_jurisdictions(active_only=True)
        assert total == 1
        assert items[0]["name"] == "GDPR"

    @pytest.mark.asyncio
    async def test_get_jurisdiction_found(self, db_session: AsyncSession) -> None:
        """Getting an existing jurisdiction returns the correct record."""
        j = Jurisdiction(name="HIPAA", region="US", version="1.0", is_active=True)
        db_session.add(j)
        await db_session.flush()

        service = JurisdictionService(db_session)
        found = await service.get_jurisdiction(j.id)
        assert found.name == "HIPAA"

    @pytest.mark.asyncio
    async def test_get_jurisdiction_not_found(self, db_session: AsyncSession) -> None:
        """Getting a non-existent jurisdiction raises NotFoundError."""
        from app.core.exceptions import NotFoundError

        service = JurisdictionService(db_session)
        with pytest.raises(NotFoundError):
            await service.get_jurisdiction(uuid.uuid4())

    @pytest.mark.asyncio
    async def test_get_rules_returns_correct_rules(self, db_session: AsyncSession) -> None:
        """Getting rules for a jurisdiction returns all its rules."""
        j = Jurisdiction(name="CCPA", region="US-CA", version="2018", is_active=True)
        db_session.add(j)
        await db_session.flush()

        rule1 = JurisdictionRule(
            jurisdiction_id=j.id,
            article_ref="Sec. 1798.100",
            clause_types=["data_protection"],
            requirement_text="Right to know",
            mandatory=True,
        )
        rule2 = JurisdictionRule(
            jurisdiction_id=j.id,
            article_ref="Sec. 1798.105",
            clause_types=["data_protection"],
            requirement_text="Right to delete",
            mandatory=True,
        )
        db_session.add(rule1)
        db_session.add(rule2)
        await db_session.flush()

        service = JurisdictionService(db_session)
        rules, total = await service.get_rules(j.id)
        assert total == 2
        refs = {r.article_ref for r in rules}
        assert "Sec. 1798.100" in refs
        assert "Sec. 1798.105" in refs

    @pytest.mark.asyncio
    async def test_get_rules_mandatory_filter(self, db_session: AsyncSession) -> None:
        """Mandatory-only filter excludes optional rules."""
        j = Jurisdiction(name="SOX", region="US", version="2002", is_active=True)
        db_session.add(j)
        await db_session.flush()

        mandatory = JurisdictionRule(
            jurisdiction_id=j.id,
            article_ref="Sec. 302",
            clause_types=["warranties"],
            requirement_text="CEO certification required",
            mandatory=True,
        )
        optional = JurisdictionRule(
            jurisdiction_id=j.id,
            article_ref="Best Practice 1",
            clause_types=["warranties"],
            requirement_text="Optional best practice",
            mandatory=False,
        )
        db_session.add(mandatory)
        db_session.add(optional)
        await db_session.flush()

        service = JurisdictionService(db_session)
        rules, total = await service.get_rules(j.id, mandatory_only=True)
        assert total == 1
        assert rules[0].article_ref == "Sec. 302"

    @pytest.mark.asyncio
    async def test_list_all_active_and_inactive(self, db_session: AsyncSession) -> None:
        """active_only=False returns all jurisdictions including inactive."""
        active = Jurisdiction(name="DORA", region="EU", version="2022", is_active=True)
        inactive = Jurisdiction(name="DEPRECATED", region="EU", version="1.0", is_active=False)
        db_session.add(active)
        db_session.add(inactive)
        await db_session.flush()

        service = JurisdictionService(db_session)
        items, total = await service.list_jurisdictions(active_only=False)
        assert total == 2
