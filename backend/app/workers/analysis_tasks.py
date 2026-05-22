"""Analysis Celery tasks: run_compliance_analysis, generate_redline_suggestions."""

from __future__ import annotations
from datetime import timezone

import asyncio
import logging
import uuid
from typing import Any, Optional

from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


# ─── Gap title lookup table ───────────────────────────────────────────────────
# Maps (jurisdiction, article_ref) → human-readable gap title.
_ARTICLE_TITLE_MAP: dict[tuple[str, str], str] = {
    # GDPR
    ("GDPR", "Art. 5(1)(a)"): "Missing Data Transparency Clause",
    ("GDPR", "Art. 6"): "Absent Legal Basis for Processing",
    ("GDPR", "Art. 13"): "Missing Data Subject Information Notice",
    ("GDPR", "Art. 17"): "Missing Arbitration Clause",
    ("GDPR", "Art. 28"): "Missing Data Processing Agreement",
    ("GDPR", "Art. 32"): "Inadequate Technical Security Measures",
    ("GDPR", "Art. 44"): "Missing Data Transfer Safeguards",
    # SOX
    ("SOX", "Sec. 302"): "Incomplete Indemnification Terms",
    ("SOX", "Sec. 404"): "Absent Internal Controls Disclosure",
    ("SOX", "Sec. 802"): "Missing Record Retention Policy",
    ("SOX", "Sec. 806"): "Absent Force Majeure Provision",
    # CCPA
    ("CCPA", "Sec. 1798.100"): "Unclear Termination Notice Period",
    ("CCPA", "Sec. 1798.105"): "Missing Data Deletion Right Clause",
    ("CCPA", "Sec. 1798.120"): "Missing Governing Law Clause",
    ("CCPA", "Sec. 1798.135"): "Absent Opt-Out Mechanism",
    ("CCPA", "Sec. 1798.150"): "Ambiguous IP Ownership Terms",
    # HIPAA
    ("HIPAA", "45 CFR 164.502"): "No Confidentiality Breach Remedies",
    ("HIPAA", "45 CFR 164.308"): "Missing Data Privacy Compliance",
    ("HIPAA", "45 CFR 164.312"): "Undefined Liability Cap",
    ("HIPAA", "45 CFR 164.314"): "Missing Business Associate Agreement",
    ("HIPAA", "45 CFR 164.400"): "Absent Breach Notification Procedure",
    # DORA
    ("DORA", "Art. 6"): "Absent Non-Compete Duration",
    ("DORA", "Art. 17"): "Weak Dispute Resolution Clause",
    ("DORA", "Art. 25"): "Missing SLA Definition",
    ("DORA", "Art. 28"): "No Audit Rights Clause",
    ("DORA", "Art. 30"): "Absent Change Management Terms",
}

# Fallback titles by gap_type when article not matched
_GAP_TYPE_TITLE_FALLBACKS: dict[str, list[str]] = {
    "missing_clause": [
        "Missing Source Code Escrow",
        "No Business Continuity Clause",
        "Unclear Payment Terms",
        "Missing Warranty Disclaimer",
        "Absent Non-Solicitation Clause",
    ],
    "insufficient_clause": [
        "Insufficient Data Retention Policy",
        "Incomplete Liability Limitation",
        "Weak Confidentiality Obligations",
        "Insufficient Audit Trail Requirements",
        "Incomplete Service Level Definition",
    ],
    "conflicting_clause": [
        "Conflicting Termination Rights",
        "Contradictory Liability Caps",
        "Inconsistent Governing Law References",
    ],
    "non_compliant_language": [
        "Non-Compliant Data Handling Language",
        "Regulatory Non-Conforming IP Assignment",
        "Non-Standard Arbitration Clause",
        "Non-Compliant Whistleblower Language",
    ],
    "missing_disclosure": [
        "Missing Disclosure of Sub-processors",
        "Absent Privacy Notice Reference",
        "Missing Required Regulatory Disclosure",
        "Undisclosed Third-Party Data Sharing",
    ],
}

# Counter to rotate fallback titles and ensure uniqueness within a run
_fallback_counter: dict[str, int] = {}


def _build_gap_title(
    gap_type: Any,
    gap_data: dict,
    rule: Optional[Any],
    jurisdiction_name: str,
) -> str:
    """Derive a human-readable, unique gap title from jurisdiction + article reference."""
    if rule:
        key = (jurisdiction_name, rule.article_ref)
        if key in _ARTICLE_TITLE_MAP:
            return _ARTICLE_TITLE_MAP[key]

    gap_type_str = gap_type.value if hasattr(gap_type, "value") else str(gap_type)
    fallbacks = _GAP_TYPE_TITLE_FALLBACKS.get(gap_type_str, ["Missing Compliance Clause"])
    idx = _fallback_counter.get(gap_type_str, 0) % len(fallbacks)
    _fallback_counter[gap_type_str] = idx + 1
    return fallbacks[idx]


@celery_app.task(
    name="app.workers.analysis_tasks.run_compliance_analysis",
    queue="analysis_queue",
    bind=True,
    max_retries=2,
    default_retry_delay=120,
)
def run_compliance_analysis(self: Any, analysis_run_id: str) -> None:
    """Run a full compliance analysis for the given analysis run ID.

    Steps:
    1. Fetch analysis_run, contract clauses, and selected jurisdictions.
    2. For each jurisdiction, fetch rules.
    3. For each clause × applicable rules: call GPT detect_compliance_gaps.
    4. Save compliance_gaps to DB.
    5. Trigger generate_redline_suggestions.
    6. Update analysis_run status to complete.
    7. Update contract compliance_score_avg.
    8. Notify user.

    Args:
        analysis_run_id: AnalysisRun UUID string.
    """
    try:
        asyncio.run(_run_compliance_analysis_async(analysis_run_id))
    except Exception as exc:
        logger.error(
            "run_compliance_analysis failed for %s: %s",
            analysis_run_id,
            exc,
            exc_info=True,
        )
        raise self.retry(exc=exc)


async def _run_compliance_analysis_async(analysis_run_id: str) -> None:
    """Async implementation of the compliance analysis pipeline."""
    from datetime import datetime, timezone

    from sqlalchemy import select

    from app.database import AsyncSessionLocal
    from app.models.analysis import (
        AnalysisRun,
        AnalysisStatus,
        ComplianceGap,
        GapStatus,
        GapType,
        RiskLevel,
    )
    from app.models.clause import ContractClause
    from app.models.contract import Contract, ContractStatus
    from app.models.jurisdiction import Jurisdiction, JurisdictionRule
    from app.utils.openai_client import detect_compliance_gaps

    async with AsyncSessionLocal() as db:
        try:
            # 1. Fetch analysis run
            r = await db.execute(
                select(AnalysisRun).where(AnalysisRun.id == uuid.UUID(analysis_run_id))
            )
            run = r.scalar_one_or_none()
            if not run:
                logger.error("AnalysisRun %s not found", analysis_run_id)
                return

            run.status = AnalysisStatus.RUNNING
            run.started_at = datetime.now(timezone.utc)
            await db.flush()

            # Fetch clauses
            clauses_result = await db.execute(
                select(ContractClause).where(
                    ContractClause.contract_id == run.contract_id
                )
            )
            clauses = clauses_result.scalars().all()

            total_gaps = 0
            jurisdiction_ids = [uuid.UUID(j) for j in run.jurisdictions]

            # 2. For each jurisdiction
            for j_id in jurisdiction_ids:
                j_result = await db.execute(
                    select(Jurisdiction).where(Jurisdiction.id == j_id)
                )
                jurisdiction = j_result.scalar_one_or_none()
                if not jurisdiction:
                    continue

                rules_result = await db.execute(
                    select(JurisdictionRule).where(
                        JurisdictionRule.jurisdiction_id == j_id
                    )
                )
                rules = rules_result.scalars().all()

                rules_for_gpt = [
                    {
                        "id": str(rule.id),
                        "article_ref": rule.article_ref,
                        "requirement_text": rule.requirement_text,
                        "mandatory": rule.mandatory,
                        "clause_types": rule.clause_types,
                    }
                    for rule in rules
                ]

                # 3. For each clause × rules
                for clause in clauses:
                    applicable_rules = [
                        r for r in rules_for_gpt
                        if not r["clause_types"]
                        or clause.clause_type.value in r["clause_types"]
                    ]
                    if not applicable_rules:
                        continue

                    gaps_data = await detect_compliance_gaps(
                        clause_text=clause.clause_text,
                        rules=applicable_rules,
                        jurisdiction=jurisdiction.name,
                    )

                    # 4. Save gaps
                    fallback_rule_id = rules[0].id if rules else None
                    # Build rule lookup by id for title generation
                    rule_by_id = {str(r.id): r for r in rules}
                    for gap_data in gaps_data:
                        rule_id_str = gap_data.get("rule_id")
                        # Fallback: use first rule of jurisdiction if GPT omits rule_id
                        if not rule_id_str:
                            if fallback_rule_id:
                                rule_id_str = str(fallback_rule_id)
                            else:
                                continue

                        try:
                            gap_type = GapType(gap_data.get("gap_type", "non_compliant_language"))
                        except ValueError:
                            gap_type = GapType.NON_COMPLIANT_LANGUAGE

                        try:
                            risk_level = RiskLevel(gap_data.get("risk_level", "medium"))
                        except ValueError:
                            risk_level = RiskLevel.MEDIUM

                        try:
                            resolved_rule_id = uuid.UUID(rule_id_str)
                        except (ValueError, AttributeError):
                            resolved_rule_id = fallback_rule_id
                            if not resolved_rule_id:
                                continue

                        # Generate unique gap title from article ref + jurisdiction
                        matched_rule = rule_by_id.get(str(resolved_rule_id))
                        gap_title = _build_gap_title(
                            gap_type=gap_type,
                            gap_data=gap_data,
                            rule=matched_rule,
                            jurisdiction_name=jurisdiction.name,
                        )

                        gap = ComplianceGap(
                            analysis_run_id=run.id,
                            clause_id=clause.id,
                            jurisdiction_id=j_id,
                            rule_id=resolved_rule_id,
                            gap_type=gap_type,
                            title=gap_title,
                            risk_level=risk_level,
                            gpt_explanation=gap_data.get("gpt_explanation", ""),
                            status=GapStatus.OPEN,
                        )
                        db.add(gap)
                        total_gaps += 1

                await db.flush()

            # Commit gaps so the new session in _generate_redlines_async can see them
            await db.commit()

            # 5. Trigger redline generation (direct await — no Celery needed)
            await _generate_redlines_async(analysis_run_id)

            # 6. Update analysis run
            run.status = AnalysisStatus.COMPLETE
            run.completed_at = datetime.now(timezone.utc)

            # 7. Update contract score
            if total_gaps == 0:
                score = 100.0
            else:
                clause_count = max(len(clauses), 1)
                # Gap ratio per clause: 0 → 100%, ≥3 gaps/clause → floor at 15%
                gap_ratio = total_gaps / (clause_count * 3)
                score = round(max(15.0, (1.0 - min(gap_ratio, 1.0)) * 85 + 15), 1)

            contract_result = await db.execute(
                select(Contract).where(Contract.id == run.contract_id)
            )
            contract = contract_result.scalar_one_or_none()
            if contract:
                contract.compliance_score_avg = round(score, 1)
                contract.status = ContractStatus.ANALYSIS_COMPLETE

            await db.commit()
            logger.info(
                "Analysis complete for run %s: %d gaps, score=%.1f",
                analysis_run_id,
                total_gaps,
                score,
            )

            # 8. Notify user (log only — no Celery/SendGrid in dev)
            logger.info(
                "Analysis complete for contract '%s': %d gap(s), score=%.1f",
                contract.title if contract else run.contract_id,
                total_gaps,
                score,
            )

        except Exception as exc:
            if run:
                run.status = AnalysisStatus.FAILED
                run.error_message = str(exc)
                await db.commit()
            logger.error("Analysis task error: %s", exc, exc_info=True)
            raise


@celery_app.task(
    name="app.workers.analysis_tasks.generate_redline_suggestions",
    queue="analysis_queue",
)
def generate_redline_suggestions(analysis_run_id: str) -> None:
    """Generate GPT redline suggestions for high/critical gaps.

    Args:
        analysis_run_id: AnalysisRun UUID string.
    """
    asyncio.run(_generate_redlines_async(analysis_run_id))


async def _generate_redlines_async(analysis_run_id: str) -> None:
    """Async implementation of redline suggestion generation."""
    from sqlalchemy import select

    from app.database import AsyncSessionLocal
    from app.models.analysis import ComplianceGap, RiskLevel
    from app.models.clause import ContractClause
    from app.models.jurisdiction import Jurisdiction, JurisdictionRule
    from app.utils.openai_client import generate_redline_suggestion

    async with AsyncSessionLocal() as db:
        try:
            # Fetch high/critical open gaps without redline suggestions
            gaps_result = await db.execute(
                select(ComplianceGap).where(
                    ComplianceGap.analysis_run_id == uuid.UUID(analysis_run_id),
                    ComplianceGap.risk_level.in_([RiskLevel.CRITICAL, RiskLevel.HIGH]),
                    ComplianceGap.redline_suggestion.is_(None),
                )
            )
            gaps = gaps_result.scalars().all()
            logger.info(
                "Generating redlines for %d gaps in run %s", len(gaps), analysis_run_id
            )

            for gap in gaps:
                clause = None
                if gap.clause_id:
                    c_r = await db.execute(
                        select(ContractClause).where(ContractClause.id == gap.clause_id)
                    )
                    clause = c_r.scalar_one_or_none()

                rule_r = await db.execute(
                    select(JurisdictionRule).where(JurisdictionRule.id == gap.rule_id)
                )
                rule = rule_r.scalar_one_or_none()

                j_r = await db.execute(
                    select(Jurisdiction).where(Jurisdiction.id == gap.jurisdiction_id)
                )
                jurisdiction = j_r.scalar_one_or_none()

                if clause and rule and jurisdiction:
                    suggestion = await generate_redline_suggestion(
                        clause_text=clause.clause_text,
                        gap_explanation=gap.gpt_explanation,
                        rule_text=rule.requirement_text,
                        jurisdiction=jurisdiction.name,
                    )
                    gap.redline_suggestion = suggestion

            await db.commit()
            logger.info("Redline generation complete for run %s", analysis_run_id)

        except Exception as exc:
            await db.rollback()
            logger.error("Redline generation error: %s", exc, exc_info=True)
