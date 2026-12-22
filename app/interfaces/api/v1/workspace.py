"""Dashboard REST endpoints: Projects/Clients/Tasks + live stats.

These go straight to the use cases, bypassing the LLM tool-call loop
entirely — a dashboard checkbox click shouldn't cost an LLM call. Edith can
still manage the same data through natural language via the
`project_management` Agent (`app/agents/project_management/`); both paths
end up at the same repositories.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import Response

from app.core.container import RequestScopedServices
from app.core.exceptions import ForbiddenError, ValidationError
from app.domain.entities import (
    Client,
    ClientAttachment,
    ClientDetail,
    Notification,
    Project,
    ProjectSummary,
Task,
    TaskStatus,
    Thought,
    User,
)
from app.interfaces.api.dependencies import get_current_user, get_request_scope
from app.interfaces.api.schemas.workspace import (
    ActivityItemView,
    AssignProjectClientRequest,
    ClientAttachmentView,
    ClientDetailView,
    ClientView,
    CreateClientRequest,
    CreateProjectRequest,
    CreateTaskRequest,
    CreateThoughtRequest,
    DashboardSummaryView,
    LinkClientAttachmentRequest,
    MonthlyTaskProgressView,
    NotificationView,
    ProjectView,
    SetTaskCategoryRequest,
    TaskView,
    ThoughtView,
    UpdateClientRequest,
    UpdateProjectTypeRequest,
    UpdateTaskRequest,
    UpdateTaskStatusRequest,
)

router = APIRouter(tags=["workspace"])


def _ensure_client_owned_by(client: Client, user: User) -> None:
    if client.user_id != user.id:
        raise ForbiddenError("This client does not belong to you.")


def _ensure_project_owned_by(project: Project, user: User) -> None:
    if project.user_id != user.id:
        raise ForbiddenError("This project does not belong to you.")


def _ensure_task_owned_by(task: Task, user: User) -> None:
    if task.user_id != user.id:
        raise ForbiddenError("This task does not belong to you.")


def _ensure_thought_owned_by(thought: Thought, user: User) -> None:
    if thought.user_id != user.id:
        raise ForbiddenError("This thought does not belong to you.")


@router.get("/dashboard/summary", response_model=DashboardSummaryView)
async def dashboard_summary(
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> DashboardSummaryView:
    summary = await scope.dashboard_summary.execute(user.id)
    return DashboardSummaryView(
        open_tasks=summary.open_tasks,
        active_projects=summary.active_projects,
        total_clients=summary.total_clients,
        unread_emails=summary.unread_emails,
        meetings_today=summary.meetings_today,
    )


@router.get("/dashboard/activity", response_model=list[ActivityItemView])
async def dashboard_activity(
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> list[ActivityItemView]:
    executions = await scope.list_activity.list_recent(user.id, limit=10)
    return [
        ActivityItemView(
            id=e.id,
            agent_name=e.agent_name,
            tool_name=e.tool_name,
            status=e.status.value,
            created_at=e.created_at,
        )
        for e in executions
    ]


def _client_view(client: Client) -> ClientView:
    return ClientView(
        id=client.id,
        name=client.name,
        created_at=client.created_at,
        email=client.email,
        phone=client.phone,
        notes=client.notes,
        has_logo=client.logo_file_id is not None,
        trello_ref=client.trello_ref,
        status=client.status,
        engagement=client.engagement,
    )


@router.get("/clients", response_model=list[ClientView])
async def list_clients(
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> list[ClientView]:
    clients = await scope.manage_clients.list_all(user.id)
    return [_client_view(c) for c in clients]


@router.post("/clients", response_model=ClientView)
async def create_client(
    body: CreateClientRequest,
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> ClientView:
    client = await scope.manage_clients.create(user.id, body.name)
    return _client_view(client)


@router.get("/clients/{client_id}", response_model=ClientDetailView)
async def get_client(
    client_id: uuid.UUID,
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> ClientDetailView:
    client = await scope.manage_clients.get_or_raise(client_id)
    _ensure_client_owned_by(client, user)
    detail: ClientDetail = await scope.manage_clients.get_detail(user.id, client_id)
    return ClientDetailView(
        client=_client_view(detail.client),
        projects=[_project_view(s) for s in detail.projects],
        tasks=[_task_view(t) for t in detail.tasks],
        attachments=[_attachment_view(a) for a in detail.attachments],
    )


@router.patch("/clients/{client_id}", response_model=ClientView)
async def update_client(
    client_id: uuid.UUID,
    body: UpdateClientRequest,
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> ClientView:
    existing = await scope.manage_clients.get_or_raise(client_id)
    _ensure_client_owned_by(existing, user)
    updated = await scope.manage_clients.update(
        client_id,
        name=body.name,
        email=body.email,
        phone=body.phone,
        notes=body.notes,
        trello_ref=body.trello_ref,
        status=body.status,
        engagement=body.engagement,
    )
    return _client_view(updated)


@router.delete("/clients/{client_id}", status_code=204)
async def delete_client(
    client_id: uuid.UUID,
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> None:
    existing = await scope.manage_clients.get_or_raise(client_id)
    _ensure_client_owned_by(existing, user)
    await scope.manage_clients.delete(client_id)


_MAX_LOGO_SIZE_BYTES = 5 * 1024 * 1024


@router.post("/clients/{client_id}/logo", response_model=ClientView)
async def upload_client_logo(
    client_id: uuid.UUID,
    logo: UploadFile = File(...),
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> ClientView:
    existing = await scope.manage_clients.get_or_raise(client_id)
    _ensure_client_owned_by(existing, user)
    if not logo.content_type or not logo.content_type.startswith("image/"):
        raise ValidationError("The logo must be an image file.")
    content = await logo.read()
    if len(content) > _MAX_LOGO_SIZE_BYTES:
        raise ValidationError("The logo image is too large (max 5MB).")
    updated = await scope.manage_clients.upload_logo(
        user.id, client_id, logo.filename or "logo", content, logo.content_type
    )
    return _client_view(updated)


@router.get("/clients/{client_id}/logo")
async def get_client_logo(
    client_id: uuid.UUID,
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> Response:
    existing = await scope.manage_clients.get_or_raise(client_id)
    _ensure_client_owned_by(existing, user)
    content, mime_type = await scope.manage_clients.get_logo(user.id, client_id)
    return Response(content=content, media_type=mime_type)


_MAX_ATTACHMENT_SIZE_BYTES = 20 * 1024 * 1024


def _attachment_view(attachment: ClientAttachment) -> ClientAttachmentView:
    return ClientAttachmentView(
        id=attachment.id,
        filename=attachment.filename,
        mime_type=attachment.mime_type,
        created_at=attachment.created_at,
        web_url=attachment.web_url,
    )


@router.post("/clients/{client_id}/attachments", response_model=ClientAttachmentView)
async def upload_client_attachment(
    client_id: uuid.UUID,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> ClientAttachmentView:
    existing = await scope.manage_clients.get_or_raise(client_id)
    _ensure_client_owned_by(existing, user)
    content = await file.read()
    if len(content) > _MAX_ATTACHMENT_SIZE_BYTES:
        raise ValidationError("The file is too large (max 20MB).")
    attachment = await scope.manage_clients.upload_attachment(
        user.id,
        client_id,
        file.filename or "attachment",
        content,
        file.content_type or "application/octet-stream",
    )
    return _attachment_view(attachment)


@router.post("/clients/{client_id}/attachments/link", response_model=ClientAttachmentView)
async def link_client_attachment(
    client_id: uuid.UUID,
    body: LinkClientAttachmentRequest,
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> ClientAttachmentView:
    existing = await scope.manage_clients.get_or_raise(client_id)
    _ensure_client_owned_by(existing, user)
    attachment = await scope.manage_clients.link_attachment(user.id, client_id, body.url)
    return _attachment_view(attachment)


@router.get("/clients/{client_id}/attachments/{attachment_id}")
async def get_client_attachment(
    client_id: uuid.UUID,
    attachment_id: uuid.UUID,
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> Response:
    existing = await scope.manage_clients.get_or_raise(client_id)
    _ensure_client_owned_by(existing, user)
    content, mime_type, filename = await scope.manage_clients.download_attachment(
        user.id, client_id, attachment_id
    )
    return Response(
        content=content,
        media_type=mime_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.delete("/clients/{client_id}/attachments/{attachment_id}", status_code=204)
async def delete_client_attachment(
    client_id: uuid.UUID,
    attachment_id: uuid.UUID,
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> None:
    existing = await scope.manage_clients.get_or_raise(client_id)
    _ensure_client_owned_by(existing, user)
    await scope.manage_clients.delete_attachment(user.id, client_id, attachment_id)


def _project_view(summary: ProjectSummary) -> ProjectView:
    return ProjectView(
        id=summary.project.id,
        name=summary.project.name,
        type=summary.project.type,
        client_id=summary.project.client_id,
        client_name=summary.client_name,
        last_task_title=summary.last_task_title,
        created_at=summary.project.created_at,
        updated_at=summary.project.updated_at,
    )


@router.get("/projects", response_model=list[ProjectView])
async def list_projects(
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> list[ProjectView]:
    summaries = await scope.manage_projects.list_all(user.id)
    return [_project_view(s) for s in summaries]


@router.post("/projects", response_model=ProjectView)
async def create_project(
    body: CreateProjectRequest,
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> ProjectView:
    project = await scope.manage_projects.create(user.id, body.name, body.client_id, body.type)
    summary = await scope.manage_projects.get_summary_or_raise(project.id)
    return _project_view(summary)


@router.patch("/projects/{project_id}/type", response_model=ProjectView)
async def update_project_type(
    project_id: uuid.UUID,
    body: UpdateProjectTypeRequest,
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> ProjectView:
    existing = await scope.manage_projects.get_or_raise(project_id)
    _ensure_project_owned_by(existing, user)
    await scope.manage_projects.update_type(project_id, body.type)
    summary = await scope.manage_projects.get_summary_or_raise(project_id)
    return _project_view(summary)


@router.patch("/projects/{project_id}/client", response_model=ProjectView)
async def assign_project_client(
    project_id: uuid.UUID,
    body: AssignProjectClientRequest,
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> ProjectView:
    existing = await scope.manage_projects.get_or_raise(project_id)
    _ensure_project_owned_by(existing, user)
    await scope.manage_projects.assign_client(project_id, body.client_id)
    summary = await scope.manage_projects.get_summary_or_raise(project_id)
    return _project_view(summary)


@router.delete("/projects/{project_id}", status_code=204)
async def delete_project(
    project_id: uuid.UUID,
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> None:
    existing = await scope.manage_projects.get_or_raise(project_id)
    _ensure_project_owned_by(existing, user)
    await scope.manage_projects.delete(project_id)


@router.get("/tasks", response_model=list[TaskView])
async def list_tasks(
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> list[TaskView]:
    tasks = await scope.manage_tasks.list_all(user.id)
    return [_task_view(t) for t in tasks]


@router.get("/tasks/progress/monthly", response_model=MonthlyTaskProgressView)
async def get_monthly_task_progress(
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> MonthlyTaskProgressView:
    progress = await scope.manage_tasks.get_monthly_progress(user.id)
    return MonthlyTaskProgressView(
        month=progress.month,
        today_day=progress.today_day,
        total_tasks=progress.total_tasks,
        daily_completed=progress.daily_completed,
    )


def _task_view(task: Task) -> TaskView:
    return TaskView(
        id=task.id,
        title=task.title,
        status=task.status,
        project_id=task.project_id,
        created_at=task.created_at,
        updated_at=task.updated_at,
        due_at=task.due_at,
        client_id=task.client_id,
        start_at=task.start_at,
        timer_started_at=task.timer_started_at,
        deliverable=task.deliverable,
        estimated_minutes=task.estimated_minutes,
        importance=task.importance,
        goal_id=task.goal_id,
        next_step=task.next_step,
        category=task.category,
        urgency=task.urgency,
        trello_card_id=task.trello_card_id,
    )


@router.post("/tasks", response_model=TaskView)
async def create_task(
    body: CreateTaskRequest,
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> TaskView:
    task = await scope.manage_tasks.create(
        user.id,
        body.title,
        body.project_id,
        body.due_at,
        body.client_id,
        body.start_at,
        body.category,
        body.urgency,
    )
    return _task_view(task)


@router.patch("/tasks/{task_id}/status", response_model=TaskView)
async def update_task_status(
    task_id: uuid.UUID,
    body: UpdateTaskStatusRequest,
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> TaskView:
    existing = await scope.manage_tasks.get_or_raise(task_id)
    _ensure_task_owned_by(existing, user)
    updated = await scope.manage_tasks.update_status(task_id, body.status)
    if existing.status != TaskStatus.DONE and updated.status == TaskStatus.DONE:
        await _complete_linked_trello_card(scope, updated)
    return _task_view(updated)


@router.post("/tasks/{task_id}/timer/start", response_model=TaskView)
async def start_task_timer(
    task_id: uuid.UUID,
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> TaskView:
    existing = await scope.manage_tasks.get_or_raise(task_id)
    _ensure_task_owned_by(existing, user)
    updated = await scope.manage_tasks.start_timer(task_id)
    return _task_view(updated)


@router.post("/tasks/{task_id}/timer/stop", response_model=TaskView)
async def stop_task_timer(
    task_id: uuid.UUID,
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> TaskView:
    existing = await scope.manage_tasks.get_or_raise(task_id)
    _ensure_task_owned_by(existing, user)
    updated = await scope.manage_tasks.stop_timer(task_id)
    return _task_view(updated)


@router.patch("/tasks/{task_id}", response_model=TaskView)
async def update_task(
    task_id: uuid.UUID,
    body: UpdateTaskRequest,
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> TaskView:
    existing = await scope.manage_tasks.get_or_raise(task_id)
    _ensure_task_owned_by(existing, user)
    updated = await scope.manage_tasks.update_details(
        task_id,
        body.title,
        body.due_at,
        body.project_id,
        body.client_id,
        body.start_at,
        body.category,
        body.urgency,
    )
    return _task_view(updated)


@router.patch("/tasks/{task_id}/category", response_model=TaskView)
async def set_task_category(
    task_id: uuid.UUID,
    body: SetTaskCategoryRequest,
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> TaskView:
    existing = await scope.manage_tasks.get_or_raise(task_id)
    _ensure_task_owned_by(existing, user)
    updated = await scope.manage_tasks.set_category(task_id, body.category)
    return _task_view(updated)


@router.delete("/tasks/{task_id}", status_code=204)
async def delete_task(
    task_id: uuid.UUID,
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> None:
    existing = await scope.manage_tasks.get_or_raise(task_id)
    _ensure_task_owned_by(existing, user)
    await scope.manage_tasks.delete(task_id); await _delete_linked_trello_card(scope, existing)


def _thought_view(thought: Thought) -> ThoughtView:
    return ThoughtView(id=thought.id, content=thought.content, created_at=thought.created_at)


@router.get("/thoughts", response_model=list[ThoughtView])
async def list_thoughts(
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> list[ThoughtView]:
    thoughts = await scope.manage_thoughts.list_all(user.id)
    return [_thought_view(t) for t in thoughts]


@router.post("/thoughts", response_model=ThoughtView)
async def create_thought(
    body: CreateThoughtRequest,
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> ThoughtView:
    thought = await scope.manage_thoughts.create(user.id, body.content)
    return _thought_view(thought)


@router.delete("/thoughts/{thought_id}", status_code=204)
async def delete_thought(
    thought_id: uuid.UUID,
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> None:
    existing = await scope.manage_thoughts.get_or_raise(thought_id)
    _ensure_thought_owned_by(existing, user)
    await scope.manage_thoughts.delete(thought_id)


def _notification_view(notification: Notification) -> NotificationView:
    return NotificationView(
        id=notification.id,
        kind=notification.kind,
        related_id=notification.related_id,
        title=notification.title,
        body=notification.body,
        created_at=notification.created_at,
        read_at=notification.read_at,
    )


@router.get("/notifications", response_model=list[NotificationView])
async def list_notifications(
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> list[NotificationView]:
    notifications = await scope.manage_notifications.list_unread(user.id)
    return [_notification_view(n) for n in notifications]


def _ensure_notification_owned_by(notification: Notification, user: User) -> None:
    if notification.user_id != user.id:
        raise ForbiddenError("This notification does not belong to you.")


@router.patch("/notifications/{notification_id}/read", response_model=NotificationView)
async def mark_notification_read(
    notification_id: uuid.UUID,
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> NotificationView:
    existing = await scope.manage_notifications.get_or_raise(notification_id)
    _ensure_notification_owned_by(existing, user)
    notification = await scope.manage_notifications.mark_read(notification_id)
    return _notification_view(notification)


@router.post("/notifications/read-all", status_code=204)
async def mark_all_notifications_read(
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> None:
    await scope.manage_notifications.mark_all_read(user.id)


async def _complete_linked_trello_card(scope: RequestScopedServices, task: Task) -> None:
    """Best-effort: mark the task's linked Trello card complete, if any.

    Never raises -- a Trello failure must not block marking the task done
    itself (the failure is logged inside complete_linked_card). Unlinked
    tasks are a no-op inside complete_linked_card.
    """
    trello_tasks = getattr(scope, "trello_tasks", None)
    if trello_tasks is None:
        return
    try:
        await trello_tasks.complete_linked_card(task)
    except Exception:
        pass


async def _delete_linked_trello_card(scope: RequestScopedServices, task: Task) -> None:
    """Best-effort: delete the task's linked Trello card, if any.

    Never raises — a Trello failure must not block deleting the task
    itself (the failure is logged inside delete_linked_card).
    """
    trello_tasks = getattr(scope, "trello_tasks", None)
    if trello_tasks is None:
        return
    try:
        await trello_tasks.delete_linked_card(task)
    except Exception:
        pass
