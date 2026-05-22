"""Remediation task CRUD tests."""

from __future__ import annotations

import uuid
from datetime import date, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.contract import Contract
from app.models.organization import Organization
from app.models.task import RemediationTask, TaskPriority, TaskStatus
from app.models.user import User
from app.services.task_service import TaskService


async def _seed_contract(db: AsyncSession, org: Organization, user: User) -> Contract:
    c = Contract(
        org_id=org.id,
        title="Task Test Contract",
        blob_url="https://example.com/task.pdf",
        sha256_hash="e" * 64,
        file_size_bytes=512,
        uploaded_by=user.id,
    )
    db.add(c)
    await db.flush()
    return c


class TestTaskService:
    """Unit tests for TaskService."""

    @pytest.mark.asyncio
    async def test_create_task(
        self, db_session: AsyncSession, test_org: Organization, test_user: User
    ) -> None:
        """create_task persists a task with OPEN status."""
        from app.schemas.task import TaskCreate

        contract = await _seed_contract(db_session, test_org, test_user)
        service = TaskService(db_session)
        task = await service.create_task(
            TaskCreate(
                contract_id=contract.id,
                title="Fix liability cap clause",
                instructions="Add a $5M cap consistent with GDPR Art. 83.",
                priority="high",
            ),
            org_id=test_org.id,
        )
        assert task.status in (TaskStatus.OPEN, TaskStatus.PENDING)
        assert task.title == "Fix liability cap clause"
        assert task.priority == TaskPriority.HIGH

    @pytest.mark.asyncio
    async def test_list_tasks_empty(
        self, db_session: AsyncSession, test_org: Organization
    ) -> None:
        """list_tasks returns empty list for new org."""
        service = TaskService(db_session)
        items, total = await service.list_tasks(org_id=test_org.id)
        assert total == 0
        assert items == []

    @pytest.mark.asyncio
    async def test_list_tasks_with_data(
        self, db_session: AsyncSession, test_org: Organization, test_user: User
    ) -> None:
        """list_tasks returns all tasks scoped to the org."""
        contract = await _seed_contract(db_session, test_org, test_user)
        for i in range(3):
            db_session.add(
                RemediationTask(
                    contract_id=contract.id,
                    title=f"Task {i}",
                    priority=TaskPriority.MEDIUM,
                    status=TaskStatus.OPEN,
                )
            )
        await db_session.flush()

        service = TaskService(db_session)
        items, total = await service.list_tasks(org_id=test_org.id)
        assert total == 3

    @pytest.mark.asyncio
    async def test_list_tasks_status_filter(
        self, db_session: AsyncSession, test_org: Organization, test_user: User
    ) -> None:
        """list_tasks status filter excludes other statuses."""
        contract = await _seed_contract(db_session, test_org, test_user)
        db_session.add(RemediationTask(
            contract_id=contract.id, title="Open task",
            priority=TaskPriority.LOW, status=TaskStatus.OPEN,
        ))
        db_session.add(RemediationTask(
            contract_id=contract.id, title="Done task",
            priority=TaskPriority.LOW, status=TaskStatus.COMPLETE,
        ))
        await db_session.flush()

        service = TaskService(db_session)
        items, total = await service.list_tasks(org_id=test_org.id, status="open")
        assert total == 1
        assert items[0].status == TaskStatus.OPEN

    @pytest.mark.asyncio
    async def test_update_task_status(
        self, db_session: AsyncSession, test_org: Organization, test_user: User
    ) -> None:
        """update_task changes status and returns updated task."""
        from app.schemas.task import TaskUpdate

        contract = await _seed_contract(db_session, test_org, test_user)
        task = RemediationTask(
            contract_id=contract.id, title="Pending task",
            priority=TaskPriority.HIGH, status=TaskStatus.OPEN,
        )
        db_session.add(task)
        await db_session.flush()

        service = TaskService(db_session)
        updated = await service.update_task(
            task_id=task.id,
            org_id=test_org.id,
            update=TaskUpdate(status="in_progress"),
        )
        assert updated.status == TaskStatus.IN_PROGRESS

    @pytest.mark.asyncio
    async def test_update_task_assignment(
        self, db_session: AsyncSession, test_org: Organization, test_user: User
    ) -> None:
        """update_task can assign task to a user."""
        from app.schemas.task import TaskUpdate

        contract = await _seed_contract(db_session, test_org, test_user)
        task = RemediationTask(
            contract_id=contract.id, title="Unassigned",
            priority=TaskPriority.MEDIUM, status=TaskStatus.OPEN,
        )
        db_session.add(task)
        await db_session.flush()

        service = TaskService(db_session)
        updated = await service.update_task(
            task_id=task.id,
            org_id=test_org.id,
            update=TaskUpdate(assigned_to=test_user.id),
        )
        assert updated.assigned_to == test_user.id

    @pytest.mark.asyncio
    async def test_update_nonexistent_task_raises(
        self, db_session: AsyncSession, test_org: Organization
    ) -> None:
        """Updating a non-existent task raises NotFoundError."""
        from app.core.exceptions import NotFoundError
        from app.schemas.task import TaskUpdate

        service = TaskService(db_session)
        with pytest.raises(NotFoundError):
            await service.update_task(
                task_id=uuid.uuid4(),
                org_id=test_org.id,
                update=TaskUpdate(status="complete"),
            )


class TestTaskEndpoints:
    """HTTP-level tests for /tasks/* endpoints."""

    @pytest.mark.asyncio
    async def test_list_tasks_empty(self, client: AsyncClient) -> None:
        """GET /tasks returns empty list."""
        response = await client.get("/api/v1/tasks")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 0
        assert data["items"] == []

    @pytest.mark.asyncio
    async def test_create_task_endpoint(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_org: Organization,
        test_user: User,
    ) -> None:
        """POST /tasks creates a task and returns 201."""
        contract = await _seed_contract(db_session, test_org, test_user)

        response = await client.post(
            "/api/v1/tasks",
            json={
                "contract_id": str(contract.id),
                "title": "Review indemnification clause",
                "priority": "high",
                "instructions": "Ensure scope matches GDPR Article 82.",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["title"] == "Review indemnification clause"
        assert data["status"] in ("open", "pending")

    @pytest.mark.asyncio
    async def test_update_task_endpoint(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_org: Organization,
        test_user: User,
    ) -> None:
        """PATCH /tasks/{id} updates status successfully."""
        contract = await _seed_contract(db_session, test_org, test_user)
        task = RemediationTask(
            contract_id=contract.id, title="HTTP Update Task",
            priority=TaskPriority.LOW, status=TaskStatus.OPEN,
        )
        db_session.add(task)
        await db_session.flush()

        response = await client.patch(
            f"/api/v1/tasks/{task.id}",
            json={"status": "in_progress"},
        )
        assert response.status_code == 200
        assert response.json()["status"] == "in_progress"

    @pytest.mark.asyncio
    async def test_update_nonexistent_task_returns_404(
        self, client: AsyncClient
    ) -> None:
        """PATCH /tasks/{unknown_id} returns 404."""
        response = await client.patch(
            f"/api/v1/tasks/{uuid.uuid4()}",
            json={"status": "complete"},
        )
        assert response.status_code == 404
