"""API v1 router — aggregates all sub-routers."""

from fastapi import APIRouter

from app.api.v1 import (
    admin,
    ai_features,
    analysis,
    analytics,
    auth,
    billing,
    clauses,
    contracts,
    jurisdictions,
    query,
    reports,
    tasks,
)

# Side-loaded Phase A+B+C voice endpoints — must be imported BEFORE include_router
# so decorators register on contracts.router before it's copied into api_router.
from app.api.v1 import _phase_bc_endpoints  # noqa: F401, E402

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(contracts.router, prefix="/contracts", tags=["Contracts"])
api_router.include_router(clauses.router, prefix="/contracts", tags=["Clauses"])
api_router.include_router(analysis.router, prefix="/contracts", tags=["Analysis"])
api_router.include_router(query.router, prefix="/contracts", tags=["Query"])
api_router.include_router(reports.router, prefix="/contracts", tags=["Reports"])
api_router.include_router(jurisdictions.router, prefix="/jurisdictions", tags=["Jurisdictions"])
api_router.include_router(tasks.router, prefix="/tasks", tags=["Tasks"])
api_router.include_router(analytics.router, prefix="/analytics", tags=["Analytics"])
api_router.include_router(billing.router, prefix="/billing", tags=["Billing"])
api_router.include_router(admin.router, prefix="/admin", tags=["Admin"])
# Sprint-1 AI surfaces: contract summary / gap explain / prescan / notifications.
# No prefix — endpoints define their own paths (some under /contracts/, /notifications).
api_router.include_router(ai_features.router, tags=["AI Features"])
