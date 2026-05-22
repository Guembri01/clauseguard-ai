"""Jurisdiction and rule management service."""

from __future__ import annotations

import logging
import uuid
from typing import List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.jurisdiction import Jurisdiction, JurisdictionRule

logger = logging.getLogger(__name__)


class JurisdictionService:
    """Handles retrieval and management of jurisdictions and their rules."""

    def __init__(self, db: AsyncSession) -> None:
        """Initialise with a database session.

        Args:
            db: Async SQLAlchemy session.
        """
        self.db = db

    async def list_jurisdictions(
        self, active_only: bool = True
    ) -> Tuple[List[dict], int]:
        """List all available jurisdictions with rule counts.

        Args:
            active_only: If True, only return active jurisdictions.

        Returns:
            Tuple of (jurisdiction dict list, total count).
        """
        query = select(Jurisdiction)
        if active_only:
            query = query.where(Jurisdiction.is_active.is_(True))

        total = (
            await self.db.execute(select(func.count()).select_from(query.subquery()))
        ).scalar_one()

        jurisdictions = (await self.db.execute(query.order_by(Jurisdiction.name))).scalars().all()

        # Batch load rule counts
        jur_ids = [j.id for j in jurisdictions]
        rule_count_result = await self.db.execute(
            select(JurisdictionRule.jurisdiction_id, func.count(JurisdictionRule.id))
            .where(JurisdictionRule.jurisdiction_id.in_(jur_ids))
            .group_by(JurisdictionRule.jurisdiction_id)
        )
        rule_counts = {row[0]: row[1] for row in rule_count_result}

        items = []
        for j in jurisdictions:
            d = {
                "id": j.id,
                "name": j.name,
                "code": getattr(j, "code", "") or "",
                "region": j.region,
                "version": j.version,
                "effective_date": j.effective_date,
                "description": j.description,
                "is_active": j.is_active,
                "created_at": j.created_at,
                "rule_count": rule_counts.get(j.id, 0),
            }
            items.append(d)
        return items, total

    async def get_jurisdiction(self, jurisdiction_id: uuid.UUID) -> Jurisdiction:
        """Retrieve a jurisdiction by ID.

        Args:
            jurisdiction_id: Jurisdiction UUID.

        Returns:
            Jurisdiction ORM object.

        Raises:
            NotFoundError: If the jurisdiction is not found.
        """
        result = await self.db.execute(
            select(Jurisdiction).where(Jurisdiction.id == jurisdiction_id)
        )
        jurisdiction = result.scalar_one_or_none()
        if not jurisdiction:
            raise NotFoundError("Jurisdiction", str(jurisdiction_id))
        return jurisdiction

    async def get_rules(
        self,
        jurisdiction_id: uuid.UUID,
        clause_type: Optional[str] = None,
        mandatory_only: bool = False,
    ) -> Tuple[List[JurisdictionRule], int]:
        """Retrieve rules for a jurisdiction with optional filtering.

        Args:
            jurisdiction_id: Jurisdiction UUID.
            clause_type: Filter rules applicable to this clause type.
            mandatory_only: If True, return only mandatory rules.

        Returns:
            Tuple of (rule list, total count).
        """
        query = select(JurisdictionRule).where(
            JurisdictionRule.jurisdiction_id == jurisdiction_id
        )
        if clause_type:
            query = query.where(
                JurisdictionRule.clause_types.any(clause_type)  # type: ignore[attr-defined]
            )
        if mandatory_only:
            query = query.where(JurisdictionRule.mandatory.is_(True))

        total = (
            await self.db.execute(select(func.count()).select_from(query.subquery()))
        ).scalar_one()

        items = (
            await self.db.execute(query.order_by(JurisdictionRule.article_ref))
        ).scalars().all()
        return list(items), total

    async def toggle_active(self, jurisdiction_id: uuid.UUID, is_active: bool) -> dict:
        """Set a jurisdiction's is_active flag."""
        result = await self.db.execute(
            select(Jurisdiction).where(Jurisdiction.id == jurisdiction_id)
        )
        j = result.scalar_one_or_none()
        if j is None:
            raise NotFoundError("Jurisdiction", str(jurisdiction_id))
        j.is_active = is_active
        await self.db.flush()
        await self.db.refresh(j)
        return {
            "id": str(j.id),
            "name": j.name,
            "region": j.region,
            "is_active": j.is_active,
        }
