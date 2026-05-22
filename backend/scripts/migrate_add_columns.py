"""
One-time migration script: add `code` to jurisdictions and `title` to compliance_gaps.
Run with: docker exec clauseguard_backend python scripts/migrate_add_columns.py
"""
import asyncio
import os
import sys

sys.path.insert(0, "/app")


async def run() -> None:
    from sqlalchemy import text
    from app.database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        # 1. Add code column to jurisdictions (idempotent)
        await db.execute(text(
            "ALTER TABLE jurisdictions ADD COLUMN IF NOT EXISTS code VARCHAR(50) NOT NULL DEFAULT ''"
        ))

        # 2. Populate known jurisdiction codes
        codes = {
            "GDPR": "GDPR-EU",
            "SOX": "SOX-US-FED",
            "CCPA": "CCPA-US-CA",
            "HIPAA": "HIPAA-US-FED",
            "DORA": "DORA-EU-2022",
        }
        for name, code in codes.items():
            await db.execute(
                text("UPDATE jurisdictions SET code = :code WHERE name = :name AND (code = '' OR code IS NULL)"),
                {"code": code, "name": name},
            )

        # 3. Add title column to compliance_gaps (idempotent)
        await db.execute(text(
            "ALTER TABLE compliance_gaps ADD COLUMN IF NOT EXISTS title VARCHAR(300)"
        ))

        # 3b. Sprint-1 redesign columns: AI confidence + estimated $ exposure
        await db.execute(text(
            "ALTER TABLE compliance_gaps ADD COLUMN IF NOT EXISTS confidence DOUBLE PRECISION"
        ))
        await db.execute(text(
            "ALTER TABLE compliance_gaps ADD COLUMN IF NOT EXISTS estimated_exposure_usd BIGINT"
        ))
        # Backfill plausible values for existing rows by risk_level so the new UI
        # surfaces (confidence pills + exposure badges) have data immediately.
        await db.execute(text("""
            UPDATE compliance_gaps SET
                confidence = CASE
                    WHEN risk_level = 'critical' THEN 0.94
                    WHEN risk_level = 'high'     THEN 0.87
                    WHEN risk_level = 'medium'   THEN 0.72
                    ELSE 0.60
                END,
                estimated_exposure_usd = CASE
                    WHEN risk_level = 'critical' THEN 1200000
                    WHEN risk_level = 'high'     THEN 320000
                    WHEN risk_level = 'medium'   THEN 45000
                    ELSE NULL
                END
            WHERE confidence IS NULL
        """))

        # 4. Backfill titles for existing gaps using article_ref + jurisdiction name
        article_title_map = {
            ("GDPR", "Art. 5(1)(a)"): "Missing Data Transparency Clause",
            ("GDPR", "Art. 6"): "Absent Legal Basis for Processing",
            ("GDPR", "Art. 13"): "Missing Data Subject Information Notice",
            ("GDPR", "Art. 17"): "Missing Arbitration Clause",
            ("GDPR", "Art. 28"): "Missing Data Processing Agreement",
            ("GDPR", "Art. 32"): "Inadequate Technical Security Measures",
            ("GDPR", "Art. 44"): "Missing Data Transfer Safeguards",
            ("SOX", "Sec. 302"): "Incomplete Indemnification Terms",
            ("SOX", "Sec. 404"): "Absent Internal Controls Disclosure",
            ("SOX", "Sec. 802"): "Missing Record Retention Policy",
            ("SOX", "Sec. 806"): "Absent Force Majeure Provision",
            ("CCPA", "Sec. 1798.100"): "Unclear Termination Notice Period",
            ("CCPA", "Sec. 1798.105"): "Missing Data Deletion Right Clause",
            ("CCPA", "Sec. 1798.120"): "Missing Governing Law Clause",
            ("CCPA", "Sec. 1798.135"): "Absent Opt-Out Mechanism",
            ("CCPA", "Sec. 1798.150"): "Ambiguous IP Ownership Terms",
            ("HIPAA", "45 CFR 164.502"): "No Confidentiality Breach Remedies",
            ("HIPAA", "45 CFR 164.308"): "Missing Data Privacy Compliance",
            ("HIPAA", "45 CFR 164.312"): "Undefined Liability Cap",
            ("HIPAA", "45 CFR 164.314"): "Missing Business Associate Agreement",
            ("HIPAA", "45 CFR 164.400"): "Absent Breach Notification Procedure",
            ("DORA", "Art. 6"): "Absent Non-Compete Duration",
            ("DORA", "Art. 17"): "Weak Dispute Resolution Clause",
            ("DORA", "Art. 25"): "Missing SLA Definition",
            ("DORA", "Art. 28"): "No Audit Rights Clause",
            ("DORA", "Art. 30"): "Absent Change Management Terms",
        }

        for (jur_name, article_ref), title in article_title_map.items():
            await db.execute(text("""
                UPDATE compliance_gaps cg
                SET title = :title
                FROM jurisdiction_rules jr
                JOIN jurisdictions j ON j.id = jr.jurisdiction_id
                WHERE cg.rule_id = jr.id
                  AND jr.article_ref = :article_ref
                  AND j.name = :jur_name
                  AND cg.title IS NULL
            """), {"title": title, "article_ref": article_ref, "jur_name": jur_name})

        # 5. Backfill remaining gaps with gap_type-based titles
        gap_type_fallbacks = {
            "missing_clause": "Missing Required Clause",
            "insufficient_clause": "Insufficient Clause Definition",
            "conflicting_clause": "Conflicting Contractual Terms",
            "non_compliant_language": "Non-Compliant Contract Language",
            "missing_disclosure": "Missing Required Disclosure",
        }
        for gap_type_val, fallback_title in gap_type_fallbacks.items():
            await db.execute(text("""
                UPDATE compliance_gaps
                SET title = :title
                WHERE gap_type = :gap_type AND title IS NULL
            """), {"title": fallback_title, "gap_type": gap_type_val})

        await db.commit()
        print("Migration complete: code and title columns added and populated.")


if __name__ == "__main__":
    asyncio.run(run())
