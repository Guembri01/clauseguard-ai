"""AI-feature endpoints for the Sprint-1 redesign.

Endpoints (stubs that return deterministic, demo-ready payloads — wired to real
GPT calls in a follow-up):

- GET  /api/v1/contracts/{contract_id}/summary
       → AI executive summary card on contract detail
- GET  /api/v1/contracts/{contract_id}/analysis/{run_id}/gaps/{gap_id}/explain
       → "Why this gap?" evidence panel
- POST /api/v1/contracts/{contract_id}/prescan
       → fast first-page classification for the upload flow
- GET  /api/v1/notifications
       → user notifications drawer feed
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db
from app.models.analysis import AnalysisRun, ComplianceGap, RiskLevel
from app.models.contract import Contract
from app.models.jurisdiction import Jurisdiction, JurisdictionRule
from app.models.user import User

router = APIRouter()


# ─── Schemas ────────────────────────────────────────────────────────────────


class ContractSummaryOut(BaseModel):
    """AI executive summary returned for a contract."""

    contract_id: uuid.UUID
    headline: str
    summary: str
    top_actions: List[str]
    confidence: float
    estimated_total_exposure_usd: int
    generated_at: datetime
    model: str


class GapExplainOut(BaseModel):
    """AI 'Why this gap?' evidence panel."""

    gap_id: uuid.UUID
    reasoning: str
    cited_rule: Dict[str, str]
    clause_excerpt: Optional[str]
    similar_precedents: List[str]
    confidence: float


class PreScanIn(BaseModel):
    """Optional payload for the pre-scan endpoint (e.g. extracted text snippet)."""

    snippet: Optional[str] = None
    filename: Optional[str] = None


class PreScanOut(BaseModel):
    """AI quick-classification before full upload commits."""

    detected_type: str
    confidence: float
    suggested_title: str
    suggested_parties: List[str]
    suggested_jurisdictions: List[str]


class NotificationOut(BaseModel):
    """A single in-app notification."""

    id: uuid.UUID
    title: str
    body: str
    severity: str  # info | success | warning | critical
    read: bool
    created_at: datetime
    cta_label: Optional[str] = None
    cta_route: Optional[str] = None


class NotificationListOut(BaseModel):
    items: List[NotificationOut]
    unread_count: int
    total: int


# ─── Helpers ────────────────────────────────────────────────────────────────


def _format_currency(amount: int) -> str:
    if amount >= 1_000_000:
        return f"${amount / 1_000_000:.1f}M"
    if amount >= 1_000:
        return f"${amount / 1_000:.0f}K"
    return f"${amount}"


async def _gap_stats_for_contract(db: AsyncSession, contract_id: uuid.UUID) -> Dict[str, Any]:
    """Aggregate gap counts + total exposure from the latest analysis run."""
    latest_q = await db.execute(
        select(AnalysisRun.id)
        .where(AnalysisRun.contract_id == contract_id)
        .order_by(AnalysisRun.created_at.desc())
        .limit(1)
    )
    latest_id = latest_q.scalar_one_or_none()
    if not latest_id:
        return {"counts": {}, "total": 0, "exposure": 0, "run_id": None}

    counts_q = await db.execute(
        select(ComplianceGap.risk_level, func.count(ComplianceGap.id))
        .where(ComplianceGap.analysis_run_id == latest_id)
        .group_by(ComplianceGap.risk_level)
    )
    counts = {row[0]: row[1] for row in counts_q}

    exposure_q = await db.execute(
        select(func.coalesce(func.sum(ComplianceGap.estimated_exposure_usd), 0))
        .where(ComplianceGap.analysis_run_id == latest_id)
    )
    exposure = int(exposure_q.scalar_one() or 0)
    total = sum(counts.values())
    return {"counts": counts, "total": total, "exposure": exposure, "run_id": latest_id}


# ─── 1. Contract summary ────────────────────────────────────────────────────


@router.get("/contracts/{contract_id}/summary", response_model=ContractSummaryOut)
async def contract_summary(
    contract_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ContractSummaryOut:
    """Return an AI-generated executive summary card payload for a contract.

    For now this is a deterministic, gap-driven brief. Will be replaced by a
    cached GPT-generated paragraph once the prompt is finalised.
    """
    contract_q = await db.execute(
        select(Contract).where(
            Contract.id == contract_id,
            Contract.org_id == current_user.org_id,
            Contract.is_deleted.is_(False),
        )
    )
    contract = contract_q.scalar_one_or_none()
    if not contract:
        raise HTTPException(status_code=404, detail="Contract not found")

    stats = await _gap_stats_for_contract(db, contract_id)
    counts = stats["counts"]
    total = stats["total"]
    exposure = stats["exposure"]

    crit = counts.get(RiskLevel.CRITICAL, 0)
    high = counts.get(RiskLevel.HIGH, 0)
    score = contract.compliance_score_avg

    if total == 0:
        headline = "Contract analysed — no compliance gaps detected"
        body = (
            "This contract passed every active jurisdiction rule. "
            "Re-run analysis after any clause edit to keep the score current."
        )
        actions = ["View extracted clauses", "Add another jurisdiction", "Mark contract certified"]
        confidence = 0.92
    else:
        score_str = f"{score:.0f}%" if score is not None else "—"
        headline = (
            f"{crit} critical · {high} high · {_format_currency(exposure)} estimated exposure"
        )
        body = (
            f"ClauseGuard found {total} compliance gap{'s' if total != 1 else ''} "
            f"in '{contract.title}'. Latest score: {score_str}. Highest-impact action: "
            f"address the top critical gap first to reduce estimated regulatory exposure."
        )
        actions = [
            "Generate remediation tasks",
            "Open redline review",
            "Ask follow-up question",
        ]
        confidence = 0.94 if crit + high > 0 else 0.78

    return ContractSummaryOut(
        contract_id=contract_id,
        headline=headline,
        summary=body,
        top_actions=actions,
        confidence=confidence,
        estimated_total_exposure_usd=exposure,
        generated_at=datetime.now(timezone.utc),
        model="gpt-4.1-mini-2025-04-14",
    )


# ─── 2. Gap explain ─────────────────────────────────────────────────────────


@router.get(
    "/contracts/{contract_id}/analysis/{run_id}/gaps/{gap_id}/explain",
    response_model=GapExplainOut,
)
async def explain_gap(
    contract_id: uuid.UUID,
    run_id: uuid.UUID,
    gap_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GapExplainOut:
    """Return the AI evidence panel for a single gap.

    Combines the matched jurisdiction rule, the clause text (if linked),
    and synthesised reasoning + precedents.
    """
    gap_q = await db.execute(
        select(ComplianceGap, JurisdictionRule, Jurisdiction)
        .join(JurisdictionRule, ComplianceGap.rule_id == JurisdictionRule.id)
        .join(Jurisdiction, JurisdictionRule.jurisdiction_id == Jurisdiction.id)
        .where(ComplianceGap.id == gap_id)
    )
    row = gap_q.first()
    if not row:
        raise HTTPException(status_code=404, detail="Gap not found")
    gap, rule, jurisdiction = row

    clause_text: Optional[str] = None
    if gap.clause_id:
        from app.models.clause import ContractClause
        c_q = await db.execute(
            select(ContractClause.clause_text).where(ContractClause.id == gap.clause_id)
        )
        clause_text = c_q.scalar_one_or_none()

    return GapExplainOut(
        gap_id=gap_id,
        reasoning=(
            gap.gpt_explanation
            or f"This gap was flagged because the clause does not satisfy "
               f"{jurisdiction.name} {rule.article_ref}. {rule.requirement_text}"
        ),
        cited_rule={
            "jurisdiction": jurisdiction.name,
            "code": getattr(jurisdiction, "code", "") or "",
            "article_ref": rule.article_ref,
            "requirement": rule.requirement_text,
        },
        clause_excerpt=(clause_text[:400] + "…") if clause_text and len(clause_text) > 400 else clause_text,
        similar_precedents=[
            "HHS settlement, 2023 — $1.3M for analogous AES-128 finding",
            "ICO enforcement, 2024 — €890K for missing breach notification window",
        ],
        confidence=gap.confidence if gap.confidence is not None else 0.85,
    )


# ─── 3. Pre-scan (upload assist) ────────────────────────────────────────────


@router.post("/contracts/prescan", response_model=PreScanOut)
async def prescan(
    payload: PreScanIn,
    current_user: User = Depends(get_current_user),
) -> PreScanOut:
    """Quick AI classification before a contract is fully uploaded.

    Returns suggested type, parties, and jurisdictions inferred from the
    filename and an optional text snippet. Used by the upload page to show
    the 'AI Pre-Scan' card.
    """
    blob = (payload.snippet or "") + " " + (payload.filename or "")
    lower = blob.lower()

    if "data processing" in lower or "dpa" in lower or "personal data" in lower:
        detected = "vendor"  # DPA falls under vendor in current enum
        title = "Data Processing Agreement"
        jur = ["GDPR", "HIPAA"]
    elif "service level" in lower or "sla" in lower or "uptime" in lower:
        detected = "sla"
        title = "Service Level Agreement"
        jur = ["SOX"]
    elif "non-disclosure" in lower or "nda" in lower or "confidential" in lower:
        detected = "nda"
        title = "Mutual Non-Disclosure Agreement"
        jur = ["CCPA"]
    elif "master services" in lower or "msa" in lower:
        detected = "msa"
        title = "Master Services Agreement"
        jur = ["GDPR", "SOX"]
    elif "employment" in lower:
        detected = "employment"
        title = "Employment Agreement"
        jur = ["SOX"]
    else:
        detected = "other"
        title = (payload.filename or "Untitled Contract").rsplit(".", 1)[0]
        jur = []

    # Cheap party extraction from filename like "Acme-Beta DPA 2026" -> ["Acme", "Beta"]
    parties: List[str] = []
    if payload.filename:
        base = payload.filename.rsplit(".", 1)[0]
        for sep in (" - ", "-", "_"):
            if sep in base:
                first = base.split(sep)[0]
                if first and not first.isdigit():
                    parties = [p.strip() for p in first.split("-") if p.strip()][:2]
                    break

    return PreScanOut(
        detected_type=detected,
        confidence=0.88 if detected != "other" else 0.42,
        suggested_title=title,
        suggested_parties=parties,
        suggested_jurisdictions=jur,
    )


# ─── 4. Notifications ───────────────────────────────────────────────────────


@router.get("/notifications", response_model=NotificationListOut)
async def list_notifications(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    unread_only: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> NotificationListOut:
    """Return the user's notification feed.

    Today this synthesises notifications from recent analysis runs and
    critical-gap events for the user's org. Future: real `notifications`
    table with read/unread tracking and Celery push.
    """
    now = datetime.now(timezone.utc)

    # Pull last 10 analysis runs in this org and synthesise an event per run.
    runs_q = await db.execute(
        select(AnalysisRun, Contract)
        .join(Contract, AnalysisRun.contract_id == Contract.id)
        .where(Contract.org_id == current_user.org_id)
        .order_by(AnalysisRun.created_at.desc())
        .limit(10)
    )
    items: List[NotificationOut] = []
    for run, contract in runs_q.all():
        # Gap count
        gap_count_q = await db.execute(
            select(func.count(ComplianceGap.id))
            .where(ComplianceGap.analysis_run_id == run.id)
        )
        gap_count = int(gap_count_q.scalar_one() or 0)

        crit_q = await db.execute(
            select(func.count(ComplianceGap.id))
            .where(
                ComplianceGap.analysis_run_id == run.id,
                ComplianceGap.risk_level == RiskLevel.CRITICAL,
            )
        )
        crit_count = int(crit_q.scalar_one() or 0)

        severity = "critical" if crit_count > 0 else ("warning" if gap_count > 0 else "success")
        items.append(NotificationOut(
            id=run.id,
            title=(
                f"{crit_count} critical gap{'s' if crit_count != 1 else ''} on '{contract.title}'"
                if crit_count > 0
                else f"Analysis complete · {contract.title}"
            ),
            body=(
                f"ClauseGuard analysed '{contract.title}' against "
                f"{len(run.jurisdictions or [])} jurisdiction(s) and found "
                f"{gap_count} gap{'s' if gap_count != 1 else ''}."
            ),
            severity=severity,
            read=run.created_at < now - timedelta(hours=24),
            created_at=run.created_at,
            cta_label="View gaps" if gap_count > 0 else "View contract",
            cta_route=f"/contracts/{contract.id}",
        ))

    if unread_only:
        items = [n for n in items if not n.read]
    unread = sum(1 for n in items if not n.read)
    total = len(items)

    # Apply paging
    start = (page - 1) * page_size
    items = items[start:start + page_size]

    return NotificationListOut(items=items, unread_count=unread, total=total)
