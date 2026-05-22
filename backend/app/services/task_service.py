"""Remediation task CRUD service."""

from __future__ import annotations

import logging
import uuid
from typing import List, Optional, Tuple  # noqa: F401

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError, NotFoundError
from app.models.task import RemediationTask, TaskStatus
from app.schemas.task import TaskCreate, TaskUpdate

logger = logging.getLogger(__name__)


class TaskService:
    """Handles creation, retrieval, and update of remediation tasks."""

    def __init__(self, db: AsyncSession) -> None:
        """Initialise with a database session.

        Args:
            db: Async SQLAlchemy session.
        """
        self.db = db

    async def create_task(
        self,
        payload: TaskCreate,
        created_by: Optional[uuid.UUID] = None,
        org_id: Optional[uuid.UUID] = None,
    ) -> RemediationTask:
        """Create a new remediation task.

        Args:
            payload: Task creation data.
            created_by: UUID of the creating user (preferred).
            org_id: Alias for created_by (accepted for API compatibility).

        Returns:
            Newly created RemediationTask ORM object.
        """
        task = RemediationTask(
            gap_id=payload.gap_id,
            contract_id=payload.contract_id,
            assigned_to=payload.assigned_to,
            created_by=created_by or org_id,
            priority=payload.priority,
            status=TaskStatus.PENDING,
            title=payload.title,
            instructions=payload.instructions,
            due_date=payload.due_date,
        )
        self.db.add(task)
        await self.db.flush()
        logger.info("Created task %s for gap %s", task.id, payload.gap_id)
        return task

    async def list_tasks(
        self,
        org_id: uuid.UUID,
        page: int = 1,
        page_size: int = 20,
        assigned_to: Optional[uuid.UUID] = None,
        status: Optional[str] = None,
        contract_id: Optional[uuid.UUID] = None,
    ) -> Tuple[List[RemediationTask], int]:
        """List tasks with optional filters.

        Args:
            org_id: Organisation UUID (via contract join for security).
            page: 1-based page number.
            page_size: Records per page.
            assigned_to: Filter by assigned user.
            status: Filter by task status.
            contract_id: Filter by contract.

        Returns:
            Tuple of (task list, total count).
        """
        from app.models.contract import Contract

        query = (
            select(RemediationTask)
            .join(Contract, RemediationTask.contract_id == Contract.id)
            .where(Contract.org_id == org_id)
        )
        if assigned_to:
            query = query.where(RemediationTask.assigned_to == assigned_to)
        if status:
            query = query.where(RemediationTask.status == status)
        if contract_id:
            query = query.where(RemediationTask.contract_id == contract_id)

        count_q = select(func.count()).select_from(query.subquery())
        total = (await self.db.execute(count_q)).scalar_one()

        query = (
            query.order_by(RemediationTask.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = (await self.db.execute(query)).scalars().all()
        return list(items), total

    async def update_task(
        self, task_id: uuid.UUID, org_id: uuid.UUID, update: TaskUpdate
    ) -> RemediationTask:
        """Update task metadata or status.

        Args:
            task_id: Task UUID.
            org_id: Organisation UUID (for access control).
            update: Fields to update.

        Returns:
            Updated RemediationTask ORM object.

        Raises:
            NotFoundError: If the task is not found in the org.
        """
        from app.models.contract import Contract

        result = await self.db.execute(
            select(RemediationTask)
            .join(Contract, RemediationTask.contract_id == Contract.id)
            .where(RemediationTask.id == task_id, Contract.org_id == org_id)
        )
        task = result.scalar_one_or_none()
        if not task:
            raise NotFoundError("RemediationTask", str(task_id))

        for field, value in update.model_dump(exclude_none=True).items():
            setattr(task, field, value)
        await self.db.flush()
        await self.db.refresh(task)
        return task