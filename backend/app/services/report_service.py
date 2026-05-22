"""PDF/DOCX report generation service using ReportLab and python-docx."""

from __future__ import annotations

import io
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.analysis import AnalysisRun, ComplianceGap
from app.models.contract import Contract
from app.models.jurisdiction import Jurisdiction

logger = logging.getLogger(__name__)


class ReportService:
    """Generates compliance reports in PDF and DOCX formats."""

    def __init__(self, db: AsyncSession) -> None:
        """Initialise with a database session.

        Args:
            db: Async SQLAlchemy session.
        """
        self.db = db

    async def _load_report_data(
        self, contract_id: uuid.UUID, analysis_run_id: uuid.UUID, org_id: uuid.UUID
    ) -> Dict[str, Any]:
        """Load all data needed for report generation.

        Args:
            contract_id: Contract UUID.
            analysis_run_id: Analysis run UUID.
            org_id: Organisation UUID.

        Returns:
            Dictionary with contract, run, gaps, and jurisdiction data.
        """
        c_result = await self.db.execute(
            select(Contract).where(Contract.id == contract_id, Contract.org_id == org_id)
        )
        contract = c_result.scalar_one_or_none()

        r_result = await self.db.execute(
            select(AnalysisRun).where(AnalysisRun.id == analysis_run_id)
        )
        run = r_result.scalar_one_or_none()

        g_result = await self.db.execute(
            select(ComplianceGap).where(ComplianceGap.analysis_run_id == analysis_run_id)
        )
        gaps = g_result.scalars().all()

        return {"contract": contract, "run": run, "gaps": list(gaps)}

    async def generate_pdf(
        self,
        contract_id: uuid.UUID,
        analysis_run_id: uuid.UUID,
        org_id: uuid.UUID,
    ) -> bytes:
        """Generate a PDF compliance report.

        Args:
            contract_id: Contract UUID.
            analysis_run_id: Analysis run UUID.
            org_id: Organisation UUID.

        Returns:
            PDF file as bytes.
        """
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib.units import cm
        from reportlab.lib import colors
        from reportlab.platypus import (
            SimpleDocTemplate,
            Paragraph,
            Spacer,
            Table,
            TableStyle,
        )

        data = await self._load_report_data(contract_id, analysis_run_id, org_id)
        contract = data["contract"]
        run = data["run"]
        gaps = data["gaps"]

        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=A4)
        styles = getSampleStyleSheet()
        elements = []

        # Title
        elements.append(Paragraph("ClauseGuard AI — Compliance Report", styles["Title"]))
        elements.append(Spacer(1, 0.5 * cm))

        # Contract summary
        if contract:
            elements.append(Paragraph(f"Contract: {contract.title}", styles["Heading2"]))
            elements.append(
                Paragraph(f"Vendor: {contract.vendor_name or 'N/A'}", styles["Normal"])
            )
            elements.append(
                Paragraph(
                    f"Type: {contract.contract_type} | Status: {contract.status}",
                    styles["Normal"],
                )
            )
            elements.append(Spacer(1, 0.5 * cm))

        # Analysis summary
        elements.append(Paragraph("Analysis Summary", styles["Heading2"]))
        if run:
            elements.append(
                Paragraph(
                    f"Run ID: {run.id} | Status: {run.status} | "
                    f"Completed: {run.completed_at or 'In progress'}",
                    styles["Normal"],
                )
            )
        elements.append(Paragraph(f"Total gaps: {len(gaps)}", styles["Normal"]))

        # Count by severity
        severity_counts: Dict[str, int] = {}
        for gap in gaps:
            severity_counts[gap.risk_level] = severity_counts.get(gap.risk_level, 0) + 1
        for level, count in sorted(severity_counts.items()):
            elements.append(Paragraph(f"  {level.upper()}: {count}", styles["Normal"]))

        elements.append(Spacer(1, 0.5 * cm))

        # Gaps table
        if gaps:
            elements.append(Paragraph("Compliance Gaps", styles["Heading2"]))
            table_data = [["Risk", "Type", "Jurisdiction", "Status", "Explanation"]]
            for gap in gaps:
                table_data.append(
                    [
                        gap.risk_level.upper(),
                        gap.gap_type,
                        str(gap.jurisdiction_id)[:8] + "...",
                        gap.status,
                        gap.gpt_explanation[:100] + "..." if len(gap.gpt_explanation) > 100 else gap.gpt_explanation,
                    ]
                )

            tbl = Table(table_data, colWidths=[2 * cm, 3 * cm, 3 * cm, 2.5 * cm, 8 * cm])
            tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                        ("FONTSIZE", (0, 0), (-1, -1), 8),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("WORDWRAP", (4, 1), (4, -1), True),
                    ]
                )
            )
            elements.append(tbl)

        elements.append(Spacer(1, 1 * cm))
        elements.append(
            Paragraph(
                "DISCLAIMER: This report is for informational purposes only and does not "
                "constitute legal advice. Consult qualified legal counsel before taking action.",
                styles["Italic"],
            )
        )
        elements.append(
            Paragraph(
                f"Generated by ClauseGuard AI on {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
                styles["Normal"],
            )
        )

        doc.build(elements)
        return buf.getvalue()

    async def generate_docx(
        self,
        contract_id: uuid.UUID,
        analysis_run_id: uuid.UUID,
        org_id: uuid.UUID,
    ) -> bytes:
        """Generate a DOCX compliance report.

        Args:
            contract_id: Contract UUID.
            analysis_run_id: Analysis run UUID.
            org_id: Organisation UUID.

        Returns:
            DOCX file as bytes.
        """
        from docx import Document
        from docx.shared import Pt, RGBColor

        data = await self._load_report_data(contract_id, analysis_run_id, org_id)
        contract = data["contract"]
        run = data["run"]
        gaps = data["gaps"]

        doc = Document()
        doc.add_heading("ClauseGuard AI — Compliance Report", 0)

        if contract:
            doc.add_heading("Contract Details", level=1)
            doc.add_paragraph(f"Title: {contract.title}")
            doc.add_paragraph(f"Vendor: {contract.vendor_name or 'N/A'}")
            doc.add_paragraph(f"Type: {contract.contract_type}")
            doc.add_paragraph(f"Status: {contract.status}")

        doc.add_heading("Compliance Gaps", level=1)
        doc.add_paragraph(f"Total Gaps Found: {len(gaps)}")

        for gap in gaps:
            doc.add_heading(
                f"{gap.risk_level.upper()} — {gap.gap_type}", level=2
            )
            doc.add_paragraph(f"Status: {gap.status}")
            doc.add_paragraph(f"Explanation: {gap.gpt_explanation}")
            if gap.redline_suggestion:
                doc.add_paragraph(f"Suggested Revision: {gap.redline_suggestion}")
            if gap.attorney_note:
                doc.add_paragraph(f"Attorney Note: {gap.attorney_note}")

        doc.add_paragraph(
            "DISCLAIMER: This report is for informational purposes only and does not "
            "constitute legal advice."
        )

        buf = io.BytesIO()
        doc.save(buf)
        return buf.getvalue()
