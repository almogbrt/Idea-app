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
        self.deleted = []

    async def get_board(self):
        todo = SimpleNamespace(id="list-todo", name="TO-DO")
        return SimpleNamespace(lists=[todo])

    async def create_card(self, list_id, title):
        self.created.append((list_id, title))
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
