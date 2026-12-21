from __future__ import annotations

import hashlib
import sqlite3
import time
import uuid
from types import SimpleNamespace
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from starlette.requests import Request

from app.core.exceptions import AuthError
from app.infrastructure import sites_service_auth as auth


@pytest.fixture
def signing_key(monkeypatch: pytest.MonkeyPatch) -> Ed25519PrivateKey:
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(serialization.Encoding.PEM,
                                           serialization.PublicFormat.SubjectPublicKeyInfo)
    monkeypatch.setattr(auth, "PUBLIC_KEY", public)
    return key


def request(path: str = "/api/v1/clients", method: str = "GET") -> Request:
    return Request({"type": "http", "scheme": "https", "server": ("source.test", 443),
                    "path": path, "query_string": b"", "headers": [], "method": method})


def token(key: Ed25519PrivateKey, **changes: Any) -> str:
    now = int(time.time())
    claims = {"iss": auth.ISSUER, "aud": auth.AUDIENCE, "sub": "idea-site-server",
              "iat": now, "exp": now + 60, "jti": str(uuid.uuid4()), "method": "GET",
              "target": "/api/v1/clients", "body_sha256": hashlib.sha256(b"").hexdigest()}
    claims.update(changes)
    return jwt.encode(claims, key, algorithm="EdDSA")


def test_only_matching_signed_requests_are_accepted(signing_key: Ed25519PrivateKey) -> None:
    value = token(signing_key)
    assert auth.verify_request_token(request(), value, b"")["sub"] == "idea-site-server"
    with pytest.raises(AuthError):
        auth.verify_request_token(request("/api/v1/projects"), value, b"")
    with pytest.raises(AuthError):
        auth.verify_request_token(request(), value, b"changed")
    for overrides in [{"aud": "other"}, {"sub": "other"}, {"jti": "bad"},
                      {"exp": int(time.time()) + 3600},
                      {"iat": int(time.time()) - 120, "exp": int(time.time()) - 60}]:
        with pytest.raises(AuthError):
            auth.verify_request_token(request(), token(signing_key, **overrides), b"")
    with pytest.raises(AuthError):
        auth.verify_request_token(request(), token(Ed25519PrivateKey.generate()), b"")


def test_key_does_not_authorize_unrelated_operations(signing_key: Ed25519PrivateKey) -> None:
    for method, path in [("POST", "/api/v1/chat"), ("POST", "/api/v1/whatsapp/send"),
                         ("DELETE", "/api/v1/clients/" + str(uuid.uuid4())),
                         ("GET", "/api/v1/auth/google/me")]:
        with pytest.raises(AuthError):
            auth.verify_request_token(request(path, method),
                                      token(signing_key, method=method, target=path), b"")


@pytest.mark.asyncio
async def test_mutation_nonce_is_durable_and_cannot_be_replayed() -> None:
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE sites_request_nonces("
               "jti TEXT PRIMARY KEY, expires_at BIGINT NOT NULL)")

    class Session:
        async def __aenter__(self) -> Session:
            return self

        async def __aexit__(self, *_args: Any) -> None:
            return None

        async def execute(self, statement: Any, parameters: Any) -> Any:
            cursor = db.execute(str(statement), parameters)
            return SimpleNamespace(scalar_one_or_none=lambda: (cursor.fetchone() or [None])[0])

        async def commit(self) -> None:
            db.commit()

    container: Any = SimpleNamespace(session_factory=Session)
    claims = {"jti": str(uuid.uuid4()), "exp": int(time.time()) + 60}
    await auth.reserve_nonce(container, claims)
    # A provider failure outside this committed transaction cannot roll it back.
    with pytest.raises(AuthError):
        await auth.reserve_nonce(container, claims)
    assert db.execute("SELECT count(*) FROM sites_request_nonces").fetchone()[0] == 1
    db.close()


def test_owner_session_is_not_required_for_signed_server_requests(
    client: Any, signing_key: Ed25519PrivateKey, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from datetime import UTC, datetime
    from unittest.mock import AsyncMock

    from app.domain.entities import User
    from app.interfaces.api import dependencies

    owner = User(id=uuid.uuid4(), google_sub="owner", email=auth.OWNER_EMAIL,
                 name="Owner", created_at=datetime.now(UTC))
    monkeypatch.setattr(dependencies, "SqlAlchemyUserRepository",
                        lambda _session: SimpleNamespace(list_all=AsyncMock(return_value=[owner])))
    client.app.dependency_overrides[dependencies.get_db_session] = lambda: object()
    container = SimpleNamespace(settings=SimpleNamespace(owner_email=auth.OWNER_EMAIL))
    client.app.dependency_overrides[dependencies.get_container] = lambda: container
    path = "/api/v1/sites/status"
    assert client.get(path).status_code == 401
    response = client.get(path, headers={"Authorization": "Bearer " + token(
        signing_key, target=path,
    )})
    assert response.status_code == 200
    assert response.json() == {"status": "connected"}
    assert "set-cookie" not in response.headers
    container.settings.owner_email = "other@example.test"
    assert client.get(path, headers={"Authorization": "Bearer " + token(
        signing_key, target=path,
    )}).status_code == 401
