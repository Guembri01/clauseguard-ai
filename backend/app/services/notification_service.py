"""Notification service: email (SendGrid stub) and in-app notifications."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class NotificationService:
    """Sends email and in-app notifications to users."""

    async def send_email(
        self,
        to_email: str,
        subject: str,
        body_html: str,
        body_text: Optional[str] = None,
    ) -> bool:
        """Send a transactional email via SendGrid.

        Args:
            to_email: Recipient email address.
            subject: Email subject line.
            body_html: HTML email body.
            body_text: Plain-text fallback body.

        Returns:
            True if the email was dispatched successfully.
        """
        from app.config import settings

        if not settings.SENDGRID_API_KEY:
            logger.warning("SendGrid not configured; email to %s suppressed", to_email)
            return False

        try:
            import sendgrid  # type: ignore
            from sendgrid.helpers.mail import Mail  # type: ignore

            sg = sendgrid.SendGridAPIClient(api_key=settings.SENDGRID_API_KEY)
            message = Mail(
                from_email=settings.EMAIL_FROM,
                to_emails=to_email,
                subject=subject,
                html_content=body_html,
                plain_text_content=body_text or "",
            )
            response = sg.send(message)
            logger.info(
                "Email sent to %s (status=%d)", to_email, response.status_code
            )
            return response.status_code in (200, 202)
        except Exception as exc:
            logger.error("SendGrid send failed: %s", exc, exc_info=True)
            return False

    async def notify_ocr_complete(self, user_email: str, contract_title: str) -> None:
        """Notify user that OCR processing is complete.

        Args:
            user_email: Recipient email.
            contract_title: Contract title for the email body.
        """
        await self.send_email(
            to_email=user_email,
            subject=f"[ClauseGuard] OCR Complete — {contract_title}",
            body_html=(
                f"<p>OCR processing for <strong>{contract_title}</strong> is complete. "
                "You can now run a compliance analysis.</p>"
            ),
        )

    async def notify_analysis_complete(
        self, user_email: str, contract_title: str, gap_count: int
    ) -> None:
        """Notify user that compliance analysis is complete.

        Args:
            user_email: Recipient email.
            contract_title: Contract title.
            gap_count: Number of compliance gaps detected.
        """
        await self.send_email(
            to_email=user_email,
            subject=f"[ClauseGuard] Analysis Complete — {contract_title}",
            body_html=(
                f"<p>Compliance analysis for <strong>{contract_title}</strong> is complete. "
                f"<strong>{gap_count}</strong> compliance gaps were detected. "
                "Log in to review and remediate.</p>"
            ),
        )

    async def notify_task_assigned(
        self, user_email: str, task_title: str, assigned_by: str
    ) -> None:
        """Notify a user that a remediation task has been assigned to them.

        Args:
            user_email: Assignee email.
            task_title: Task title.
            assigned_by: Name or email of the assigner.
        """
        await self.send_email(
            to_email=user_email,
            subject=f"[ClauseGuard] Task Assigned: {task_title}",
            body_html=(
                f"<p>A remediation task has been assigned to you by <strong>{assigned_by}</strong>: "
                f"<strong>{task_title}</strong>. Please log in to review and complete it.</p>"
            ),
        )
