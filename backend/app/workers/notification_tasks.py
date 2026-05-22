"""Notification Celery tasks."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(
    name="app.workers.notification_tasks.send_notification",
    queue="notifications_queue",
)
def send_notification(user_email: str, subject: str, message: str) -> None:
    """Send an email notification to a user.

    Args:
        user_email: Recipient email address.
        subject: Email subject.
        message: Plain-text message body.
    """
    asyncio.run(_send_notification_async(user_email, subject, message))


async def _send_notification_async(user_email: str, subject: str, message: str) -> None:
    """Async email dispatch via NotificationService."""
    from app.services.notification_service import NotificationService

    service = NotificationService()
    body_html = f"<p>{message}</p>"
    await service.send_email(
        to_email=user_email,
        subject=subject,
        body_html=body_html,
        body_text=message,
    )


@celery_app.task(
    name="app.workers.notification_tasks.send_deadline_reminders",
    queue="notifications_queue",
)
def send_deadline_reminders() -> None:
    """Send deadline reminders for overdue or soon-due remediation tasks.

    Runs daily at 08:00 UTC via Celery Beat.
    """
    asyncio.run(_send_deadline_reminders_async())


async def _send_deadline_reminders_async() -> None:
    """Query overdue tasks and send reminder emails."""
    from datetime import date, timedelta

    from sqlalchemy import select

    from app.database import AsyncSessionLocal
    from app.models.task import RemediationTask, TaskStatus
    from app.models.user import User
    from app.services.notification_service import NotificationService

    service = NotificationService()
    today = date.today()
    tomorrow = today + timedelta(days=1)

    async with AsyncSessionLocal() as db:
        try:
            # Mark overdue tasks
            overdue_result = await db.execute(
                select(RemediationTask).where(
                    RemediationTask.due_date < today,
                    RemediationTask.status.notin_(
                        [TaskStatus.COMPLETE, TaskStatus.OVERDUE]
                    ),
                )
            )
            overdue_tasks = overdue_result.scalars().all()
            for task in overdue_tasks:
                task.status = TaskStatus.OVERDUE

            await db.commit()

            # Send reminders for tasks due tomorrow
            due_tomorrow_result = await db.execute(
                select(RemediationTask).where(
                    RemediationTask.due_date == tomorrow,
                    RemediationTask.assigned_to.isnot(None),
                    RemediationTask.status.notin_([TaskStatus.COMPLETE]),
                )
            )
            due_tasks = due_tomorrow_result.scalars().all()

            for task in due_tasks:
                user_result = await db.execute(
                    select(User).where(User.id == task.assigned_to)
                )
                user = user_result.scalar_one_or_none()
                if user:
                    await service.send_email(
                        to_email=user.email,
                        subject=f"[ClauseGuard] Task Due Tomorrow: {task.title}",
                        body_html=(
                            f"<p>Your remediation task <strong>{task.title}</strong> "
                            f"is due tomorrow ({tomorrow}). Please complete it in time.</p>"
                        ),
                    )

            logger.info(
                "Deadline reminders: %d overdue marked, %d reminders sent",
                len(overdue_tasks),
                len(due_tasks),
            )

        except Exception as exc:
            logger.error("Deadline reminders failed: %s", exc, exc_info=True)
