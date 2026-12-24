"""Signed tasks-sync endpoint: auth, snapshot, apply create/delete."""

import asyncio
import base64
import json
import time
import uuid
from types import SimpleNamespace

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.application.use_cases.trello_tasks import TrelloTasksUseCase
from app.core.config import get_settings
from app.infrastructure.db.models import Base, TaskModel, TaskSyncLinkModel, UserModel
from app.infrastructure.db.repositories.task_repository import SqlAlchemyTaskRepository
from app.interfaces.api.dependencies import get_db_session
from app.interfaces.api.v1.tasks_sync import get_trello_tasks
from app.main import create_app

OWNER = "owner@example.com"
URL = "/api/v1/internal/tasks-sync"


class FakeTrello:
    def __init__(self):
        self.created = []
        self.created_due = []
        self.deleted = []

    async def get_board(self):
        todo = SimpleNamespace(id="list-todo", name="TO-DO", cards=[SimpleNamespace(id="card-1")])
        return SimpleNamespace(lists=[todo])

    async def create_card(self, list_id, title, due=None):
        self.created.append((list_id, title))
        self.created_due.append(due)
        return SimpleNamespace(id="card-1", name=title, due=None)

    async def get_card(self, card_id):
        return SimpleNamespace(id=card_id, name="x", due=None)

    async def delete_card(self, card_id):
        self.deleted.append(card_id)
        return True

    async def complete_card(self, card_id):
        return True


def _keypair():
    private = Ed25519PrivateKey.generate()
    public_b64 = base64.b64encode(
        private.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
    ).decode()
    return private, public_b64


def _headers(private, body: bytes):
    ts = str(int(time.time()))
    signature = private.sign(f"{ts}.".encode() + body)
    return {
        "X-Sync-Timestamp": ts,
        "X-Sync-Signature": base64.b64encode(signature).decode(),
        "Content-Type": "application/json",
    }


def _setup(app_env, monkeypatch):
    private, public_b64 = _keypair()
    monkeypatch.setenv("TASKS_SYNC_PUBLIC_KEY", public_b64)
    monkeypatch.setenv("OWNER_EMAIL", OWNER)
    get_settings.cache_clear()
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    tables = [UserModel.__table__, TaskModel.__table__, TaskSyncLinkModel.__table__]

    async def init():
        async with engine.begin() as conn:
            await conn.run_sync(lambda c: Base.metadata.create_all(c, tables=tables))
        maker = async_sessionmaker(engine, expire_on_commit=False)
        async with maker() as session:
            session.add(UserModel(id=uuid.uuid4(), google_sub="owner-sub", email=OWNER, name="Owner"))
            session.add(
                UserModel(id=uuid.uuid4(), google_sub="other-sub", email="other@example.com", name="Other")
            )
            await session.commit()
        return maker

    maker = asyncio.run(init())
    fake = FakeTrello()

    async def override_session():
        async with maker() as session:
            yield session
            await session.commit()

    def override_trello(session: AsyncSession = Depends(get_db_session)):
        return TrelloTasksUseCase(SqlAlchemyTaskRepository(session), fake)

    app = create_app()
    app.dependency_overrides[get_db_session] = override_session
    app.dependency_overrides[get_trello_tasks] = override_trello
    return private, TestClient(app), fake


def test_unsigned_and_bad_signature_rejected(app_env, monkeypatch):
    private, client, _fake = _setup(app_env, monkeypatch)
    assert client.get(URL).status_code == 401
    headers = _headers(private, b"")
    headers["X-Sync-Signature"] = base64.b64encode(b"x" * 64).decode()
    assert client.get(URL, headers=headers).status_code == 401
    body = json.dumps({"actions": []}).encode()
    assert client.post(URL + "/apply", content=body).status_code == 401


def test_snapshot_and_apply_create_delete(app_env, monkeypatch):
    private, client, fake = _setup(app_env, monkeypatch)
    snapshot = client.get(URL, headers=_headers(private, b""))
    assert snapshot.status_code == 200
    assert snapshot.json()["tasks"] == []

    payload = {
        "actions": [
            {
                "action": "create",
                "space_task_id": "space-1",
                "title": "משימת בדיקה",
                "due_at": "2026-12-25T09:00:00+02:00",
                "start_at": "2026-12-25T08:00:00+02:00",
                "importance": "high",
            }
        ]
    }
    body = json.dumps(payload).encode()
    created = client.post(URL + "/apply", content=body, headers=_headers(private, body))
    assert created.status_code == 200, created.text
    result = created.json()["results"][0]
    assert result["status"] == "ok", result
    assert result["idea_os_id"]
    assert result["trello_card_id"] == "card-1"
    assert fake.created == [("list-todo", "משימת בדיקה")]

    snapshot = client.get(URL, headers=_headers(private, b""))
    tasks = snapshot.json()["tasks"]
    assert len(tasks) == 1
    assert tasks[0]["id"] == result["idea_os_id"]
    assert tasks[0]["space_task_id"] == "space-1"
    assert tasks[0]["importance"] == "high"
    assert tasks[0]["trello_card_id"] == "card-1"

    payload = {"actions": [{"action": "delete", "space_task_id": "space-1"}]}
    body = json.dumps(payload).encode()
    deleted = client.post(URL + "/apply", content=body, headers=_headers(private, body))
    assert deleted.status_code == 200, deleted.text
    assert deleted.json()["results"][0]["status"] == "ok"
    assert fake.deleted == ["card-1"]

    snapshot = client.get(URL, headers=_headers(private, b""))
    assert snapshot.json()["tasks"] == []
    links = snapshot.json()["links"]
    assert len(links) == 1
    assert links[0]["deleted_at"] is not None


class _GuardFakeTrello:
    def __init__(self, list_name, fail=False):
        self.list_name = list_name
        self.fail = fail
        self.completed = []
        self.deleted = []
        self.archived = []

    async def get_board(self):
        if self.fail:
            raise RuntimeError("trello down")
        lst = SimpleNamespace(id="l1", name=self.list_name, cards=[SimpleNamespace(id="card-x")])
        return SimpleNamespace(id="b1", lists=[lst])

    async def complete_card(self, card_id):
        self.completed.append(card_id)
        return True

    async def delete_card(self, card_id):
        self.deleted.append(card_id)
        return True

    async def archive_card(self, card_id):
        self.archived.append(card_id)
        return True


def _guard_run(list_name, fail=False):
    import asyncio

    from app.application.use_cases.trello_tasks import TrelloTasksUseCase

    fake = _GuardFakeTrello(list_name, fail=fail)
    use_case = TrelloTasksUseCase(None, fake)
    task = SimpleNamespace(trello_card_id="card-x")
    completed = asyncio.run(use_case.complete_linked_card(task))
    deleted = asyncio.run(use_case.delete_linked_card(task))
    return fake, completed, deleted


def test_todo_card_completes_and_deletes():
    fake, completed, deleted = _guard_run("TO-DO")
    assert completed is True and deleted is True
    assert fake.completed == ["card-x"]
    assert fake.deleted == ["card-x"]


def test_client_card_is_never_touched():
    fake, completed, deleted = _guard_run("לקוחות פעילים")
    assert completed is False and deleted is False
    assert fake.completed == [] and fake.deleted == [] and fake.archived == []


def test_list_check_failure_never_deletes():
    fake, completed, deleted = _guard_run("TO-DO", fail=True)
    assert completed is False and deleted is False
    assert fake.completed == [] and fake.deleted == [] and fake.archived == []


def test_dated_client_task_creates_local_task():
    import asyncio

    from app.interfaces.api.v1.trello import _create_dated_local_task

    created = []

    class _TT:
        async def create_card_task(self, user_id, title, due):
            created.append((user_id, title, due))
            return object()

    scope = SimpleNamespace(trello_tasks=_TT())
    user = SimpleNamespace(id="u1")
    body = SimpleNamespace(due_date="2026-12-23", client_name="עבד")
    asyncio.run(_create_dated_local_task(scope, user, body, "להתקשר"))
    assert created[0][1] == "עבד: להתקשר"
    assert created[0][2].strftime("%Y-%m-%d") == "2026-12-23"


def test_done_marks_matching_checklist_item():
    import asyncio
    from datetime import datetime

    from app.application.use_cases.trello_tasks import TrelloTasksUseCase

    marked = []
    item = SimpleNamespace(id="i1", name="להתקשר · 23.12.2026", state="incomplete")
    client_card = SimpleNamespace(id="client-1", checklists=[SimpleNamespace(items=[item])])
    todo = SimpleNamespace(id="l1", name="TO-DO", cards=[SimpleNamespace(id="card-x")])
    clients = SimpleNamespace(id="l2", name="לקוחות פעילים", cards=[client_card])

    class _Fake(_GuardFakeTrello):
        async def get_board(self):
            return SimpleNamespace(id="b1", lists=[todo, clients])

        async def complete_checklist_item(self, card_id, item_id):
            marked.append((card_id, item_id))
            return True

    fake = _Fake("TO-DO")
    task = SimpleNamespace(id="t1", title="עבד: להתקשר", trello_card_id="card-x", due_at=datetime(2026, 12, 23, 9, 0))
    assert asyncio.run(TrelloTasksUseCase(None, fake).complete_linked_card(task)) is True
    assert marked == [("client-1", "i1")]
    assert fake.deleted == []
