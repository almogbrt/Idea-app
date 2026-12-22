"""Signed internal tasks-sync endpoint (stage 1).

Same Ed25519 pattern as POST /internal/marketing-plan, with a separate
keypair: TASKS_SYNC_PUBLIC_KEY in config. Empty key disables the
endpoint (verify_signature fails closed). Signature is over
"<timestamp>.<raw body>" with a 5-minute replay window; headers are
X-Sync-Timestamp / X-Sync-Signature. GET signs the empty body.

Only dated actions sync (boss decision); project/client cards stay in
IDEA OS and Trello. Creating a dated action here creates a Trello card
in TO-DO via TrelloTasksUseCase.create_card_task, like quick-add, with
the same internal fallback when Trello is unavailable.
"""

import hashlib
import json
import logging
import uuid
from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.use_cases.manage_workspace import ManageTasksUseCase
from app.application.use_cases.trello_tasks import TrelloTasksUseCase
from app.core.config import get_settings
from app.domain.entities import Task, TaskCategory, TaskStatus, TaskUrgency
from app.infrastructure.db.models import TaskModel, TaskSyncLinkModel
from app.infrastructure.db.repositories.task_repository import (
    SqlAlchemyTaskRepository,
)
from app.infrastructure.db.repositories.user_repository import (
    SqlAlchemyUserRepository,
)
from app.interfaces.api.dependencies import get_db_session
from app.interfaces.api.v1.marketing import verify_signature

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/internal/tasks-sync", tags=["internal"])


class SyncAction(BaseModel):
    action: Literal["create", "update", "status", "delete"]
    space_task_id: str = Field(min_length=1, max_length=255)
    idea_os_id: uuid.UUID | None = None
    title: str | None = Field(default=None, max_length=500)
    status: str | None = None
    due_at: datetime | None = None
    start_at: datetime | None = None
    client_id: uuid.UUID | None = None
    importance: str | None = None
    category: str | None = None
    urgency: str | None = None


class ApplyRequest(BaseModel):
    actions: list[SyncAction] = Field(min_length=1, max_length=200)


def get_trello_tasks(
    request: Request,
    session: AsyncSession = Depends(get_db_session),
) -> TrelloTasksUseCase:
    container = request.app.state.container
    return TrelloTasksUseCase(
        SqlAlchemyTaskRepository(session), container.trello_client
    )


def _verify(request: Request, body: bytes) -> None:
    settings = get_settings()
    verify_signature(
        settings.tasks_sync_public_key,
        request.headers.get("x-sync-timestamp", ""),
        request.headers.get("x-sync-signature", ""),
        body,
    )


async def _owner_id(session: AsyncSession) -> uuid.UUID:
    email = (get_settings().owner_email or "").strip().lower()
    if not email:
        raise HTTPException(503, "owner is not configured")
    users = await SqlAlchemyUserRepository(session).list_all()
    matches = [u for u in users if (u.email or "").lower() == email]
    if len(matches) != 1:
        raise HTTPException(503, "owner account is not uniquely configured")
    return matches[0].id


def _task_dict(task: Task, space_task_id: str | None) -> dict[str, Any]:
    return {
        "id": str(task.id),
        "title": task.title,
        "status": task.status.value,
        "due_at": task.due_at.isoformat() if task.due_at else None,
        "start_at": task.start_at.isoformat() if task.start_at else None,
        "client_id": str(task.client_id) if task.client_id else None,
        "importance": task.importance.value if task.importance else None,
        "trello_card_id": task.trello_card_id,
        "updated_at": task.updated_at.isoformat() if task.updated_at else None,
        "space_task_id": space_task_id,
    }


def _hash(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()


async def _link(session: AsyncSession, space_task_id: str) -> TaskSyncLinkModel | None:
    stmt = select(TaskSyncLinkModel).where(
        TaskSyncLinkModel.space_task_id == space_task_id
    )
    return (await session.execute(stmt)).scalar_one_or_none()


async def _upsert_link(session: AsyncSession, task: Task, space_task_id: str, deleted: bool = False) -> TaskSyncLinkModel:
    link = await _link(session, space_task_id)
    if link is None:
        link = TaskSyncLinkModel(space_task_id=space_task_id)
        session.add(link)
    link.idea_os_id = task.id
    link.trello_card_id = task.trello_card_id
    link.last_synced_hash = _hash(_task_dict(task, space_task_id))
    link.deleted_at = datetime.now(UTC) if deleted else None
    await session.flush()
    return link


async def _set_importance(session: AsyncSession, task_id: uuid.UUID, importance: str | None) -> None:
    if not importance:
        return
    model = await session.get(TaskModel, task_id)
    if model is not None:
        model.importance = importance
        await session.flush()


async def _apply_status(trello: TrelloTasksUseCase, manage: ManageTasksUseCase, _owner_id: uuid.UUID, task: Task, status: str | None) -> Task:
    if status is None or TaskStatus(status) == task.status:
        return task
    new_status = TaskStatus(status)
    if new_status == TaskStatus.DONE and task.trello_card_id:
        try:
            await trello.complete_linked_card(task)
        except Exception:
            logger.exception("tasks-sync: Trello complete failed")
    return await manage.update_status(task.id, new_status)


@router.get("")
async def snapshot(
    request: Request,
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    _verify(request, await request.body())
    owner_id = await _owner_id(session)
    manage = ManageTasksUseCase(SqlAlchemyTaskRepository(session))
    tasks = await manage.list_all(owner_id)
    links = list((await session.execute(select(TaskSyncLinkModel))).scalars())
    by_idea = {link.idea_os_id: link for link in links}
    active = [t for t in tasks if t.status != TaskStatus.DONE]
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "tasks": [
            _task_dict(
                t, by_idea[t.id].space_task_id if t.id in by_idea else None
            )
            for t in active
        ],
        "links": [
            {
                "idea_os_id": str(link.idea_os_id),
                "space_task_id": link.space_task_id,
                "trello_card_id": link.trello_card_id,
                "last_synced_hash": link.last_synced_hash,
                "deleted_at": (
                    link.deleted_at.isoformat() if link.deleted_at else None
                ),
            }
            for link in links
        ],
    }


@router.post("/apply")
async def apply_actions(
    request: Request,
    session: AsyncSession = Depends(get_db_session),
    trello: TrelloTasksUseCase = Depends(get_trello_tasks),
) -> dict[str, Any]:
    body = await request.body()
    _verify(request, body)
    payload = ApplyRequest.model_validate_json(body)
    owner_id = await _owner_id(session)
    repo = SqlAlchemyTaskRepository(session)
    manage = ManageTasksUseCase(repo)
    results = []
    for item in payload.actions:
        try:
            result = await _apply_one(
                session, repo, manage, trello, owner_id, item
            )
        except Exception as exc:
            logger.exception("tasks-sync: action failed")
            result = {
                "space_task_id": item.space_task_id,
                "action": item.action,
                "status": "error",
                "error": str(exc),
            }
        results.append(result)
    await session.flush()
    return {"results": results}


async def _resolve(repo: SqlAlchemyTaskRepository, session: AsyncSession, owner_id: uuid.UUID, item: SyncAction) -> tuple[Task | None, TaskSyncLinkModel | None]:
    link = await _link(session, item.space_task_id)
    idea_id = item.idea_os_id or (link.idea_os_id if link else None)
    if idea_id is None:
        return None, link
    task = await repo.get(idea_id)
    if task is not None and task.user_id != owner_id:
        task = None
    return task, link


async def _apply_one(session: AsyncSession, repo: SqlAlchemyTaskRepository, manage: ManageTasksUseCase, trello: TrelloTasksUseCase, owner_id: uuid.UUID, item: SyncAction) -> dict[str, Any]:
    task, link = await _resolve(repo, session, owner_id, item)
    if item.action == "delete":
        if task is not None:
            if task.trello_card_id:
                try:
                    await trello.delete_linked_card(task)
                except Exception:
                    logger.exception("tasks-sync: Trello delete failed")
            await manage.delete(task.id)
            await _upsert_link(session, task, item.space_task_id, deleted=True)
            idea_id = str(task.id)
        elif link is not None:
            link.deleted_at = datetime.now(UTC)
            await session.flush()
            idea_id = str(link.idea_os_id)
        else:
            raise ValueError("task not found")
        return {
            "space_task_id": item.space_task_id,
            "action": item.action,
            "status": "ok",
            "idea_os_id": idea_id,
            "trello_card_id": None,
        }
    if task is None:
        if item.action != "create":
            raise ValueError("task not found")
        if not item.title or not item.title.strip():
            raise ValueError("title is required")
        if item.due_at is None and item.start_at is None:
            raise ValueError("only dated actions sync: due_at/start_at required")
        task = None
        try:
            task = await trello.create_card_task(
                owner_id, item.title.strip(), item.due_at
            )
        except Exception:
            logger.exception("tasks-sync: Trello create failed, fallback")
        if task is None:
            task = await manage.quick_capture(owner_id, item.title.strip())
    fields = item.model_fields_set
    task = await manage.update_details(
        task.id,
        title=item.title.strip() if item.title else task.title,
        due_at=item.due_at if "due_at" in fields else task.due_at,
        project_id=task.project_id,
        client_id=item.client_id if "client_id" in fields else task.client_id,
        start_at=item.start_at if "start_at" in fields else task.start_at,
        category=TaskCategory(item.category) if item.category else task.category,
        urgency=TaskUrgency(item.urgency) if item.urgency else task.urgency,
    )
    await _set_importance(session, task.id, item.importance)
    task = await _apply_status(trello, manage, owner_id, task, item.status)
    task = await repo.get(task.id) or task
    await _upsert_link(session, task, item.space_task_id)
    return {
        "space_task_id": item.space_task_id,
        "action": item.action,
        "status": "ok",
        "idea_os_id": str(task.id),
        "trello_card_id": task.trello_card_id,
    }
