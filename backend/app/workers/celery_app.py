"""Celery application factory with Redis broker and beat schedule."""

from __future__ import annotations

from celery import Celery
from celery.schedules import crontab

from app.config import settings

celery_app = Celery(
    "clauseguard",
    broker=settings.REDIS_URL,
    backend="cache+memory://",
    include=[
        "app.workers.ocr_tasks",
        "app.workers.analysis_tasks",
        "app.workers.indexing_tasks",
        "app.workers.report_tasks",
        "app.workers.notification_tasks",
    ],
)

celery_app.conf.update(
    # Serialisation
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    # Timezone
    timezone="UTC",
    enable_utc=True,
    # Result expiry
    result_expires=86400,  # 24 hours
    # Task routing
    task_routes={
        "app.workers.ocr_tasks.*": {"queue": "ocr_queue"},
        "app.workers.analysis_tasks.*": {"queue": "analysis_queue"},
        "app.workers.indexing_tasks.*": {"queue": "indexing_queue"},
        "app.workers.report_tasks.*": {"queue": "reports_queue"},
        "app.workers.notification_tasks.*": {"queue": "notifications_queue"},
    },
    # Retry settings
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    # Beat schedule
    beat_schedule={
        "check-overdue-tasks": {
            "task": "app.workers.notification_tasks.send_deadline_reminders",
            "schedule": crontab(hour=8, minute=0),  # Daily at 08:00 UTC
        },
    },
    # Dev mode: run tasks eagerly (in-process) — no Redis needed
    task_always_eager=True,
    task_eager_propagates=False,
)
