"""Remediation task schemas."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class TaskCreate(BaseModel):
    """Create a remediation task for a compliance gap."""

    gap_id: Optional[uuid.UUID] = None
    contract_id: uuid.UUID
    title: str = Field(min_length=1, max_length=500)
    assigned_to: Optional[uuid.UUID] = None
    priority: str = "medium"
    due_date: Optional[date] = None
    instructions: Optional[str] = Field(default=None, max_length=5000)


class TaskUpdate(BaseModel):
    """Partially update an existing task."""

    title: Optional[str] = Field(default=None, min_length=1, max_length=500)
    assigned_to: Optional[uuid.UUID] = None
    priority: Optional[str] = None
    status: Optional[str] = None
    due_date: Optional[date] = None
    instructions: Optional[str] = None


class TaskOut(BaseModel):
    """Task representation as returned by the API."""

    id: uuid.UUID
    gap_id: Optional[uuid.UUID]
    contract_id: uuid.UUID
    assigned_to: Optional[uuid.UUID]
    created_by: Optional[uuid.UUID]
    priority: str
    status: str
    title: str
    instructions: Optional[str]
    due_date: Optional[date]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TaskListOut(BaseModel):
    """Paginated task list."""

    items: List[TaskOut]
    total: int
    page: int
    page_size: int
