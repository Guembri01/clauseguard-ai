"""Analytics API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db
from app.models.user import User
from app.services.analytics_service import AnalyticsService

router = APIRouter()


@router.get("/portfolio")
async def portfolio_dashboard(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Return portfolio-level compliance analytics for the organisation.

    Includes contract counts, compliance score averages, gap severity
    breakdowns, and a 6-month compliance trend.
    """
    service = AnalyticsService(db)
    return await service.get_portfolio_summary(current_user.org_id)


@router.get("/overview")
async def overview(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Alias for /portfolio (back-compat for older clients and demo scripts)."""
    service = AnalyticsService(db)
    return await service.get_portfolio_summary(current_user.org_id)
