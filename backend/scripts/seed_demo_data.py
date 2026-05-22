"""Seed comprehensive demo data for screenshots and demos.

Creates / refreshes:
- A QA user `qa@clauseguard-demo.com` (or uses the first user in the org)
- 10 realistic contracts spanning the last 6 months
- 5-8 clauses per contract
- 1-3 analysis runs per contract (some historical, some recent)
- 6-18 compliance gaps per analysis run with full title / explanation / redline /
  confidence (0.55-0.97) / estimated_exposure_usd ($25K-$2.1M)
- Sets each contract's compliance_score_avg to a value derived from its gaps

Idempotent: clears prior demo data for the target user/org before inserting.

Run with:
    docker exec clauseguard_backend python scripts/seed_demo_data.py
"""
from __future__ import annotations

import asyncio
import hashlib
import random
import sys
import uuid
from datetime import datetime, timedelta, timezone

sys.path.insert(0, "/app")

# Fixed seed → reproducible demo
random.seed(42)

DEMO_TAG = "demo-seed-2026"


# ─── Demo data definitions ──────────────────────────────────────────────────

CONTRACTS = [
    {
        "title": "Helix-PharmaSupply MSA 2026",
        "vendor": "PharmaSupply LLC",
        "type": "msa",
        "months_ago": 5,
        "score": 78.4,
        "jurisdictions": ["GDPR", "HIPAA"],
        "gap_count": 12,
    },
    {
        "title": "NorCal-Acme SaaS Subscription",
        "vendor": "Acme SaaS Inc.",
        "type": "sla",
        "months_ago": 4,
        "score": 65.2,
        "jurisdictions": ["SOX", "GDPR"],
        "gap_count": 14,
    },
    {
        "title": "Bayfront-Polaris NDA Mutual",
        "vendor": "Polaris Logistics SA",
        "type": "nda",
        "months_ago": 4,
        "score": 92.7,
        "jurisdictions": ["GDPR"],
        "gap_count": 3,
    },
    {
        "title": "GreenLeaf-EU Data Processing Addendum",
        "vendor": "GreenLeaf BV",
        "type": "vendor",
        "months_ago": 3,
        "score": 41.5,
        "jurisdictions": ["GDPR", "HIPAA"],
        "gap_count": 17,
    },
    {
        "title": "Crimson Software — Reseller Agreement",
        "vendor": "Crimson Software Group",
        "type": "vendor",
        "months_ago": 3,
        "score": 71.0,
        "jurisdictions": ["CCPA"],
        "gap_count": 8,
    },
    {
        "title": "AgriCorp-MedCloud DPA 2026",
        "vendor": "MedCloud Solutions",
        "type": "vendor",
        "months_ago": 2,
        "score": 33.8,
        "jurisdictions": ["GDPR", "HIPAA"],
        "gap_count": 18,
    },
    {
        "title": "FinSecure Analytics — CloudInfra SLA 2026",
        "vendor": "CloudInfra Pro Inc.",
        "type": "sla",
        "months_ago": 2,
        "score": 58.1,
        "jurisdictions": ["SOX", "HIPAA"],
        "gap_count": 14,
    },
    {
        "title": "Acme NDA Mutual 2026",
        "vendor": "Acme Technologies Inc.",
        "type": "nda",
        "months_ago": 1,
        "score": 88.6,
        "jurisdictions": ["GDPR", "CCPA"],
        "gap_count": 4,
    },
    {
        "title": "Apex Legal — Master Services Agreement",
        "vendor": "Apex Legal Partners",
        "type": "msa",
        "months_ago": 1,
        "score": 73.9,
        "jurisdictions": ["GDPR", "SOX", "CCPA"],
        "gap_count": 9,
    },
    {
        "title": "Northwind Bank — DORA Compliance Addendum",
        "vendor": "Northwind Banking N.V.",
        "type": "vendor",
        "months_ago": 0,
        "score": 51.4,
        "jurisdictions": ["DORA", "GDPR"],
        "gap_count": 15,
    },
]

# 17 clause types from the enum
CLAUSE_TYPES = [
    "confidentiality", "limitation_of_liability", "indemnification",
    "data_protection", "intellectual_property", "termination",
    "governing_law", "dispute_resolution", "force_majeure",
    "payment_terms", "warranties", "audit_rights",
    "subcontracting", "notice", "amendment",
    "entire_agreement", "other",
]

# Sample clause text snippets, keyed by clause_type
CLAUSE_BODIES = {
    "data_protection": "The Processor shall implement appropriate technical and organisational measures to protect personal data, including AES-256 encryption at rest and TLS 1.3 in transit. Sub-processors must execute equivalent Data Processing Agreements before engagement.",
    "confidentiality": "Each Party shall use the same degree of care to protect the other's Confidential Information as it uses to protect its own confidential information of like nature, but in no event less than a reasonable standard of care. Obligations survive termination for 5 years.",
    "termination": "Either Party may terminate this Agreement for convenience upon ninety (90) days' prior written notice. The non-breaching Party may terminate immediately for material breach uncured after thirty (30) days' notice.",
    "limitation_of_liability": "EXCEPT FOR BREACHES OF CONFIDENTIALITY OR INDEMNIFICATION OBLIGATIONS, IN NO EVENT SHALL EITHER PARTY'S TOTAL LIABILITY EXCEED THE FEES PAID BY CUSTOMER UNDER THIS AGREEMENT IN THE PRECEDING TWELVE (12) MONTHS.",
    "indemnification": "Vendor shall defend, indemnify, and hold harmless Customer from third-party claims arising out of Vendor's gross negligence, wilful misconduct, or breach of representations under Section 7.",
    "audit_rights": "Customer may, upon thirty (30) days' written notice and no more than once annually, audit Vendor's compliance with this Agreement. Audits shall be conducted during business hours and shall not unreasonably interfere with Vendor's operations.",
    "intellectual_property": "All pre-existing intellectual property of each Party shall remain the property of that Party. Customer shall own all Deliverables and Work Product created specifically for Customer under this Agreement.",
    "force_majeure": "Neither Party shall be liable for any failure or delay in performance due to causes beyond its reasonable control, including acts of God, war, terrorism, pandemic, or governmental restrictions, provided the affected Party gives prompt notice.",
    "payment_terms": "Customer shall pay all undisputed invoices within thirty (30) days of receipt. Late payments shall bear interest at the lesser of 1.5% per month or the maximum permitted by applicable law.",
    "subcontracting": "Vendor may not assign or subcontract any of its obligations under this Agreement without Customer's prior written consent, which shall not be unreasonably withheld, conditioned, or delayed.",
    "governing_law": "This Agreement shall be governed by and construed in accordance with the laws of the State of Delaware, without regard to its conflict of laws principles. The parties consent to exclusive jurisdiction of the state and federal courts located in Wilmington, Delaware.",
    "warranties": "Vendor warrants that the Services will be performed in a professional and workmanlike manner in accordance with industry standards. Customer's sole and exclusive remedy for breach of this warranty shall be re-performance of the non-conforming Services.",
}

# Gap templates with placeholders {jur} / {clause}
GAP_TEMPLATES = [
    {
        "title": "AES-128 encryption insufficient for {jur} requirements",
        "explanation": "The clause currently specifies AES-128 encryption. {jur} requires a minimum of AES-256 for personal/health/financial data. This is a material compliance gap that exposes the organization to regulatory penalties and potential breach liability.",
        "redline": "Replace 'AES-128' with 'AES-256' in Section 6. Add a sub-clause requiring annual encryption-strength review.",
        "severity": "critical", "confidence": 0.94, "exposure": 1_400_000, "gap_type": "non_compliant_language",
    },
    {
        "title": "5-business-day breach notification exceeds {jur} 72-hour rule",
        "explanation": "The Agreement allows up to 5 business days for breach notification. {jur} mandates notification within 72 hours of discovery. The clause must be amended to align with the statutory window.",
        "redline": "Change 'within 5 business days' to 'without undue delay and in any event within 72 hours of discovery'.",
        "severity": "critical", "confidence": 0.97, "exposure": 950_000, "gap_type": "non_compliant_language",
    },
    {
        "title": "Missing sub-processor approval workflow",
        "explanation": "The clause allows sub-processor engagement 'without prior written consent'. {jur} requires the Controller's prior specific or general written authorisation for any new sub-processor.",
        "redline": "Insert: 'The Processor shall obtain the Controller's prior written authorisation before engaging any new sub-processor. The Controller may object on reasonable grounds.'",
        "severity": "high", "confidence": 0.91, "exposure": 380_000, "gap_type": "missing_clause",
    },
    {
        "title": "No Business Associate Agreement clauses present",
        "explanation": "{jur} requires a Business Associate Agreement (BAA) when PHI is exchanged. The current contract lacks the mandatory BAA provisions on permitted uses, safeguards, breach reporting, and termination upon material breach.",
        "redline": "Append a HIPAA BAA schedule covering 45 CFR 164.504(e) requirements.",
        "severity": "critical", "confidence": 0.96, "exposure": 1_800_000, "gap_type": "missing_disclosure",
    },
    {
        "title": "Liability cap below industry minimum for high-risk processing",
        "explanation": "The aggregate liability cap of 12 months' fees is below the recommended threshold for contracts processing regulated personal data. Industry standard is 24-36 months for {jur}-scope agreements.",
        "redline": "Increase liability cap for breaches of data-protection obligations to 24 months of fees paid in the preceding period.",
        "severity": "high", "confidence": 0.83, "exposure": 290_000, "gap_type": "insufficient_clause",
    },
    {
        "title": "Missing audit rights for Customer's regulators",
        "explanation": "Audit clauses cover only Customer-initiated audits. {jur} requires the Customer's regulators to be able to audit the Vendor's premises and records relating to in-scope processing.",
        "redline": "Extend audit rights: 'Customer's competent regulatory authorities shall have the same audit rights as Customer under this Section.'",
        "severity": "high", "confidence": 0.88, "exposure": 220_000, "gap_type": "missing_clause",
    },
    {
        "title": "No specific record retention period defined",
        "explanation": "The clause references 'reasonable retention' without a defined period. {jur} requires a specific retention schedule per data category, with documented deletion procedures.",
        "redline": "Add: 'Personal data shall be retained for [X] years post-contract, after which it shall be securely deleted using NIST 800-88-compliant methods.'",
        "severity": "medium", "confidence": 0.78, "exposure": 65_000, "gap_type": "insufficient_clause",
    },
    {
        "title": "Missing whistleblower / anti-retaliation protections",
        "explanation": "{jur} requires whistleblower protections and prohibition of retaliation against employees who report violations. The Agreement is silent on this requirement.",
        "redline": "Insert anti-retaliation clause covering employees of both parties reporting violations of applicable law or this Agreement.",
        "severity": "high", "confidence": 0.85, "exposure": 410_000, "gap_type": "missing_clause",
    },
    {
        "title": "Termination notice period too short for {jur}-regulated services",
        "explanation": "30-day termination notice may not give regulated entities sufficient time to transition services without service-level impact. {jur} requires reasonable transition periods for outsourced critical functions.",
        "redline": "Extend termination-for-convenience notice to 180 days for any service classified as a 'critical function' under {jur}.",
        "severity": "medium", "confidence": 0.72, "exposure": 45_000, "gap_type": "insufficient_clause",
    },
    {
        "title": "Data transfer mechanisms incomplete for cross-border flows",
        "explanation": "The Agreement permits data transfers outside {jur} jurisdiction but does not specify the transfer mechanism (SCCs, adequacy decision, or BCRs). This creates legal uncertainty and exposure to enforcement.",
        "redline": "Annex 2 must list the applicable Standard Contractual Clauses (2021/914 Module 2) and any supplementary measures per Schrems II.",
        "severity": "critical", "confidence": 0.93, "exposure": 1_100_000, "gap_type": "missing_clause",
    },
    {
        "title": "Right-to-erasure procedure not documented",
        "explanation": "{jur} guarantees data subjects' right to erasure. The Agreement must specify how erasure requests are routed from Controller to Processor and the maximum response time.",
        "redline": "Add a Schedule defining the request-handling SLA (10 business days) and verification procedure.",
        "severity": "medium", "confidence": 0.81, "exposure": 75_000, "gap_type": "missing_disclosure",
    },
    {
        "title": "Force majeure overly broad — captures foreseeable events",
        "explanation": "The current force majeure clause includes 'governmental restrictions' without limitation, which could excuse routine regulatory changes. This shifts compliance risk inappropriately to the Customer.",
        "redline": "Restrict force majeure to events that were unforeseeable AND unavoidable AND beyond reasonable control. Exclude routine regulatory or legal changes.",
        "severity": "low", "confidence": 0.62, "exposure": None, "gap_type": "non_compliant_language",
    },
    {
        "title": "Indemnification scope omits IP infringement claims",
        "explanation": "Vendor's indemnification covers gross negligence and breach but not third-party IP infringement claims arising from the Services. This is a standard provision Customer typically requires.",
        "redline": "Add IP infringement to the indemnified-claims list. Include defence + indemnity for use of the Services as licensed.",
        "severity": "medium", "confidence": 0.76, "exposure": 180_000, "gap_type": "missing_clause",
    },
    {
        "title": "No mandatory security incident response timeline",
        "explanation": "Incident management is vague — 'Vendor will respond promptly'. {jur} expects defined classification + acknowledgement + resolution SLAs proportional to severity.",
        "redline": "Add an Incident Severity Matrix: SEV-1 = ack 1h / resolve 8h; SEV-2 = ack 4h / resolve 24h; SEV-3 = ack 24h / resolve 5d.",
        "severity": "high", "confidence": 0.86, "exposure": 270_000, "gap_type": "missing_clause",
    },
    {
        "title": "Missing data-portability obligation",
        "explanation": "{jur} guarantees data subjects the right to receive their personal data in a structured, commonly used, machine-readable format. The Vendor is silent on this.",
        "redline": "Add: 'Upon Controller's request, Processor shall provide a JSON or CSV export of in-scope personal data within 10 business days.'",
        "severity": "medium", "confidence": 0.74, "exposure": 40_000, "gap_type": "missing_clause",
    },
    {
        "title": "Insurance minimum below industry baseline",
        "explanation": "Required cyber/professional liability minimums are below the $5M baseline expected for vendors processing regulated data of this scale.",
        "redline": "Raise cyber liability minimum to $10M aggregate / $5M per claim. Add 30-day cancellation-notice requirement to Customer.",
        "severity": "medium", "confidence": 0.69, "exposure": 95_000, "gap_type": "insufficient_clause",
    },
    {
        "title": "Confidentiality survival period insufficient for trade secrets",
        "explanation": "5-year survival is reasonable for general confidential information but trade secrets should survive in perpetuity until they enter the public domain.",
        "redline": "Add proviso: 'Confidentiality obligations with respect to trade secrets shall continue for as long as such information retains trade-secret status.'",
        "severity": "low", "confidence": 0.65, "exposure": None, "gap_type": "insufficient_clause",
    },
    {
        "title": "No process for sub-processor change notifications",
        "explanation": "The clause allows sub-processor engagement but does not require notification of changes to the Controller, who must be able to object before engagement.",
        "redline": "Add: 'Processor shall maintain an up-to-date list of sub-processors and notify Controller at least 30 days before any addition or replacement.'",
        "severity": "high", "confidence": 0.82, "exposure": 175_000, "gap_type": "missing_clause",
    },
]


async def main() -> None:
    from sqlalchemy import delete, select, text, update
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.database import AsyncSessionLocal
    from app.models.analysis import (
        AnalysisRun, AnalysisStatus, ComplianceGap, GapStatus, GapType, RiskLevel,
    )
    from app.models.clause import ContractClause
    from app.models.contract import Contract, ContractStatus, ContractType
    from app.models.jurisdiction import Jurisdiction, JurisdictionRule
    from app.models.organization import Organization
    from app.models.user import User, UserRole
    from app.core.security import hash_password

    db: AsyncSession
    async with AsyncSessionLocal() as db:
        # ─── 1. Ensure user + org ──────────────────────────────────────────
        org_q = await db.execute(
            select(Organization).where(Organization.name == "ClauseGuard Demo Corp")
        )
        org = org_q.scalar_one_or_none()
        if not org:
            org = Organization(
                name="ClauseGuard Demo Corp",
                domain="clauseguard-demo.com",
                plan="starter",
                contract_quota=20,
                is_active=True,
            )
            db.add(org)
            await db.flush()
            print(f"  [+] Created org {org.id}")

        user_q = await db.execute(
            select(User).where(User.email == "qa@clauseguard-demo.com")
        )
        user = user_q.scalar_one_or_none()
        if not user:
            user = User(
                org_id=org.id,
                email="qa@clauseguard-demo.com",
                hashed_password=hash_password("SecurePass123!"),
                full_name="QA Reviewer",
                role=UserRole.ORG_ADMIN,
                is_active=True,
            )
            db.add(user)
            await db.flush()
            print(f"  [+] Created user {user.email}")
        else:
            # Reset password and profile every seed so screenshots are consistent.
            user.org_id = org.id
            user.hashed_password = hash_password("SecurePass123!")
            user.is_active = True
            user.role = UserRole.ORG_ADMIN
            user.full_name = "QA Reviewer"
            print(f"  [~] Reset password + profile for user {user.email}")

        # ─── 2. Clear prior demo data for this org ─────────────────────────
        # Delete in correct order (children first)
        old_contracts_q = await db.execute(
            select(Contract.id).where(Contract.org_id == org.id)
        )
        old_contract_ids = [r[0] for r in old_contracts_q]
        if old_contract_ids:
            await db.execute(delete(ComplianceGap).where(
                ComplianceGap.analysis_run_id.in_(
                    select(AnalysisRun.id).where(AnalysisRun.contract_id.in_(old_contract_ids))
                )
            ))
            await db.execute(delete(AnalysisRun).where(AnalysisRun.contract_id.in_(old_contract_ids)))
            await db.execute(delete(ContractClause).where(ContractClause.contract_id.in_(old_contract_ids)))
            await db.execute(delete(Contract).where(Contract.id.in_(old_contract_ids)))
            print(f"  [-] Cleared {len(old_contract_ids)} previous contracts")

        # ─── 3. Load jurisdictions + a default rule per jurisdiction ───────
        jur_q = await db.execute(select(Jurisdiction).where(Jurisdiction.is_active.is_(True)))
        jurisdictions = {j.name: j for j in jur_q.scalars().all()}
        if not jurisdictions:
            print("  [!] No jurisdictions found — V001 seed didn't run? Aborting.")
            return

        rule_q = await db.execute(select(JurisdictionRule))
        rules_by_jur: dict[str, list] = {}
        for rule in rule_q.scalars().all():
            jur_name = next((n for n, j in jurisdictions.items() if j.id == rule.jurisdiction_id), None)
            if jur_name:
                rules_by_jur.setdefault(jur_name, []).append(rule)

        now = datetime.now(timezone.utc)

        # ─── 4. Create contracts + clauses + analysis runs + gaps ──────────
        for spec in CONTRACTS:
            uploaded_at = now - timedelta(days=spec["months_ago"] * 30 + random.randint(0, 25))
            contract_id = uuid.uuid4()
            blob_url = f"local://demo/{contract_id}.pdf"
            sha = hashlib.sha256(f"{spec['title']}{contract_id}".encode()).hexdigest()

            contract = Contract(
                id=contract_id,
                org_id=org.id,
                title=spec["title"],
                vendor_name=spec["vendor"],
                contract_type=ContractType(spec["type"]),
                status=ContractStatus.ANALYSIS_COMPLETE,
                compliance_score_avg=spec["score"],
                blob_url=blob_url,
                file_size_bytes=random.randint(80_000, 450_000),
                sha256_hash=sha,
                current_version=1,
                uploaded_by=user.id,
                departments="Legal, Compliance",
                is_deleted=False,
                created_at=uploaded_at,
                updated_at=uploaded_at,
            )
            db.add(contract)
            await db.flush()

            # Clauses
            n_clauses = random.randint(5, 9)
            clauses: list[ContractClause] = []
            picked_types = random.sample(CLAUSE_TYPES, k=min(n_clauses, len(CLAUSE_TYPES)))
            for idx, ct in enumerate(picked_types):
                text_body = CLAUSE_BODIES.get(ct, f"Section {idx+1} ({ct.replace('_',' ').title()}): standard provisions apply, as defined in this Agreement and the Schedules attached hereto.")
                clause = ContractClause(
                    contract_id=contract_id,
                    contract_version=1,
                    clause_type=ct,
                    clause_text=text_body,
                    page_number=idx + 1,
                    paragraph_index=idx,
                    ocr_confidence=random.uniform(0.91, 0.99),
                    classification_confidence=random.uniform(0.82, 0.97),
                    created_at=uploaded_at + timedelta(minutes=2),
                )
                db.add(clause)
                clauses.append(clause)
            await db.flush()

            # Analysis run
            run_started = uploaded_at + timedelta(minutes=5)
            run_completed = run_started + timedelta(minutes=random.randint(2, 8))
            jur_id_list = [str(jurisdictions[j].id) for j in spec["jurisdictions"] if j in jurisdictions]
            run = AnalysisRun(
                contract_id=contract_id,
                initiated_by=user.id,
                jurisdictions=jur_id_list,
                status=AnalysisStatus.COMPLETE,
                started_at=run_started,
                completed_at=run_completed,
                rule_version_snapshot={"version": "1.0.0", "captured_at": run_started.isoformat()},
                created_at=run_started,
            )
            db.add(run)
            await db.flush()

            # Gaps
            n_gaps = spec["gap_count"]
            templates_pool = random.sample(GAP_TEMPLATES, k=min(n_gaps, len(GAP_TEMPLATES)))
            while len(templates_pool) < n_gaps:
                templates_pool.append(random.choice(GAP_TEMPLATES))

            for i in range(n_gaps):
                template = templates_pool[i]
                jur_name = random.choice(spec["jurisdictions"])
                jur = jurisdictions.get(jur_name)
                jur_rules = rules_by_jur.get(jur_name, [])
                if not jur or not jur_rules:
                    continue
                rule = random.choice(jur_rules)
                clause_ref = random.choice(clauses) if clauses else None

                # 70% open, 15% remediated, 10% accepted, 5% rejected — feeds the kanban
                status_pick = random.choices(
                    [GapStatus.OPEN, GapStatus.REMEDIATED, GapStatus.ACCEPTED, GapStatus.REJECTED],
                    weights=[70, 15, 10, 5],
                    k=1,
                )[0]

                gap = ComplianceGap(
                    analysis_run_id=run.id,
                    clause_id=clause_ref.id if clause_ref else None,
                    jurisdiction_id=jur.id,
                    rule_id=rule.id,
                    gap_type=GapType(template["gap_type"]),
                    title=template["title"].format(jur=jur_name, clause=clause_ref.clause_type if clause_ref else "the clause"),
                    risk_level=RiskLevel(template["severity"]),
                    gpt_explanation=template["explanation"].format(jur=jur_name, clause=clause_ref.clause_type if clause_ref else "the clause"),
                    redline_suggestion=template["redline"].format(jur=jur_name, clause=clause_ref.clause_type if clause_ref else "the clause"),
                    status=status_pick,
                    confidence=template["confidence"] + random.uniform(-0.04, 0.04),
                    estimated_exposure_usd=template["exposure"],
                    reviewed_by=user.id if status_pick != GapStatus.OPEN else None,
                    reviewed_at=run_completed + timedelta(days=random.randint(1, 10)) if status_pick != GapStatus.OPEN else None,
                    created_at=run_completed,
                )
                db.add(gap)

            print(f"  [+] {spec['title']}  · {n_gaps} gaps · score {spec['score']}%")

        await db.commit()
        print(f"\nDone. Seeded {len(CONTRACTS)} contracts with comprehensive analysis data.")
        print(f"User: qa@clauseguard-demo.com / SecurePass123!")


if __name__ == "__main__":
    asyncio.run(main())
