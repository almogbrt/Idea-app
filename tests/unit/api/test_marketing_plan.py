"""Live marketing-plan sync: signed push, authenticated read, fallback."""

from __future__ import annotations

import base64
import json
import time
from collections.abc import AsyncIterator, Iterator
from typing import Any

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

from app.core.exceptions import AuthError
from app.interfaces.api.dependencies import get_current_user, get_db_session
from app.interfaces.api.v1.marketing import verify_signature

PAYLOAD = {
    "source": "מרחב IDEA תוכן ושיווק",
    "syncedAt": "2026-12-21 15:30",
    "items": [
        {
            "date": "2026-12-24",
            "time": "19:30",
            "title": "10 מספרים לבדוק כל שבוע",
            "format": "קרוסלה",
            "mediaCount": 6,
            "autoPublish": True,
            "note": "",
            "status": "scheduled",
            "targets": "אינסטגרם · פייסבוק · Threads — עסקי ופרטי",
        }
    ],
}


def _keypair() -> tuple[Ed25519PrivateKey, str]:
    key = Ed25519PrivateKey.generate()
    pub = key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    return key, base64.b64encode(pub).decode()


def _sign(key: Ed25519PrivateKey, ts: int, body: bytes) -> str:
    return base64.b64encode(key.sign(f"{ts}.".encode() + body)).decode()


class FakeSession:
    def __init__(self) -> None:
        self.row: Any = None

    async def get(self, _model: Any, _pk: Any) -> Any:
        return self.row

    def add(self, row: Any) -> None:
        self.row = row

    async def flush(self) -> None:
        pass

    async def commit(self) -> None:
        pass

    async def rollback(self) -> None:
        pass


@pytest.fixture
def sync_client(
    app_env: None, monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[TestClient, Ed25519PrivateKey, FakeSession]]:
    key, pub_b64 = _keypair()
    monkeypatch.setenv("MARKETING_SYNC_PUBLIC_KEY", pub_b64)
    from app.core.config import get_settings

    get_settings.cache_clear()
    from app.main import create_app

    app = create_app()
    fake = FakeSession()

    async def fake_session() -> AsyncIterator[FakeSession]:
        yield fake

    async def fake_user() -> Any:
        return object()

    app.dependency_overrides[get_db_session] = fake_session
    app.dependency_overrides[get_current_user] = fake_user
    with TestClient(app, base_url="http://testserver") as test_client:
        yield test_client, key, fake
    get_settings.cache_clear()


def test_verify_signature_accepts_fresh_valid() -> None:
    key, pub_b64 = _keypair()
    body = b'{"items":[]}'
    ts = int(time.time())
    verify_signature(pub_b64, str(ts), _sign(key, ts, body), body)


def test_verify_signature_rejects_tampered_and_stale() -> None:
    key, pub_b64 = _keypair()
    body = b'{"items":[]}'
    ts = int(time.time())
    with pytest.raises(AuthError):
        verify_signature(pub_b64, str(ts), _sign(key, ts, body), b'{"items":[1]}')
    stale = ts - 3600
    with pytest.raises(AuthError):
        verify_signature(pub_b64, str(stale), _sign(key, stale, body), body)


def test_signed_push_then_read_roundtrip(
    sync_client: tuple[TestClient, Ed25519PrivateKey, FakeSession],
) -> None:
    client, key, _fake = sync_client
    body = json.dumps(PAYLOAD, ensure_ascii=False).encode()
    ts = int(time.time())
    resp = client.post(
        "/api/v1/internal/marketing-plan",
        content=body,
        headers={
            "Content-Type": "application/json",
            "X-Sync-Timestamp": str(ts),
            "X-Sync-Signature": _sign(key, ts, body),
        },
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["items"] == 1

    got = client.get("/api/v1/marketing-plan")
    assert got.status_code == 200
    assert got.json()["items"][0]["title"] == PAYLOAD["items"][0]["title"]


def test_unsigned_push_rejected(
    sync_client: tuple[TestClient, Ed25519PrivateKey, FakeSession],
) -> None:
    client, _key, _fake = sync_client
    resp = client.post("/api/v1/internal/marketing-plan", json=PAYLOAD)
    assert resp.status_code in (401, 403)


def test_read_falls_back_to_bundled_snapshot(
    sync_client: tuple[TestClient, Ed25519PrivateKey, FakeSession],
) -> None:
    client, _key, _fake = sync_client
    got = client.get("/api/v1/marketing-plan")
    assert got.status_code == 200
    assert "items" in got.json()
