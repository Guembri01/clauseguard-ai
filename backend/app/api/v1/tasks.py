"""Remediation tasks API endpoints."""

from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db
from app.models.task import RemediationTask
from app.models.user import User
from app.schemas.task import TaskCreate, TaskListOut, TaskOut, TaskUpdate
from app.services.task_service import TaskService

router = APIRouter()


@router.post("", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
async def create_task(
    payload: TaskCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> RemediationTask:
    """Create a remediation task for a compliance gap."""
    service = TaskService(db)
    return await service.create_task(payload, created_by=current_user.id)


@router.get("", response_model=TaskListOut)
async def list_tasks(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    assigned_to: Optional[uuid.UUID] = Query(default=None),
    task_status: Optional[str] = Query(default=None, alias="status"),
    contract_id: Optional[uuid.UUID] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TaskListOut:
    """List remediation tasks for the current organisation."""
    service = TaskService(db)
    items, total = await service.list_tasks(
        org_id=current_user.org_id,
        page=page,
        page_size=page_size,
        assigned_to=assigned_to,
        status=task_status,
        contract_id=contract_id,
    )
    return TaskListOut(items=items, total=total, page=page, page_size=page_size)


@router.patch("/{task_id}", response_model=TaskOut)
async def update_task(
    task_id: uuid.UUID,
    update: TaskUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> RemediationTask:
    """Update task status, assignment, or metadata (also used by Kanban drag-drop)."""
    service = TaskService(db)
    return await service.update_task(task_id, current_user.org_id, update)
