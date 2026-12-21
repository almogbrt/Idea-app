"""Authenticate narrowly scoped, short-lived requests from the private IDEA Site.

The private signing key is held by Sites' encrypted server secrets. Only the
public verification key is deployed here. No browser cookie or Google token is
exported to the Site. Mutating requests reserve a durable nonce before any
provider operation, including when the provider or the main transaction fails.
"""
from __future__ import annotations

import hashlib
import hmac
import re
import time
import uuid
from typing import Any

import jwt
from fastapi import Request
from sqlalchemy import text

from app.core.container import Container
from app.core.exceptions import AuthError

ISSUER = "https://idea-agency-hub.flowerylemon16.chatgpt.site"
AUDIENCE = "https://idea-os-edith-li6wteq5nq-uc.a.run.app"
OWNER_EMAIL = "almogbrt@gmail.com"
PUBLIC_KEY = """-----BEGIN PUBLIC KEY-----
MCowBQYDK2VwAyEAU7LKVS9jjJEPF94Ox7c0+Wxx9yoSIS1vbjgDiogbEgQ=
-----END PUBLIC KEY-----
"""
UUID = r"[0-9a-fA-F-]{36}"
ID = r"[0-9a-f]{24}"
READS = [
    r"/clients", rf"/clients/{UUID}", r"/projects", r"/tasks", r"/trello/board",
    r"/calendar/events", r"/files", r"/finance/cash-flow(?:/(?:forecast|daily))?",
    r"/sites/status", r"/marketing-plan", 
    r"/whatsapp/inbox", rf"/clients/{UUID}/attachments/{UUID}",
]
WRITES = {
    "POST": [r"/clients", r"/projects", r"/calendar/events", r"/trello/tasks",
             rf"/clients/{UUID}/attachments",
             rf"/sites/projects/trello/{ID}/remove", rf"/sites/projects/native/{UUID}/remove"],
    "PATCH": [rf"/clients/{UUID}", rf"/projects/{UUID}/(?:type|client)",
              rf"/trello/cards/{ID}", rf"/trello/cards/{ID}/items/{ID}"],
}
QUERY_KEYS = {"time_min", "time_max", "max_results", "limit", "today"}


def verify_request_token(request: Request, token: str, body: bytes) -> dict[str, Any]:
    try:
        claims: dict[str, Any] = jwt.decode(
            token, PUBLIC_KEY, algorithms=["EdDSA"], issuer=ISSUER, audience=AUDIENCE,
            leeway=5, options={"require": [
                "exp", "iat", "jti", "sub", "method", "target", "body_sha256",
            ]},
        )
        now = int(time.time())
        if claims["sub"] != "idea-site-server" or not isinstance(claims["iat"], int):
            raise ValueError("subject")
        if not isinstance(claims["exp"], int) or not 0 < claims["exp"] - claims["iat"] <= 60:
            raise ValueError("lifetime")
        if abs(now - claims["iat"]) > 65 or str(uuid.UUID(claims["jti"])) != claims["jti"]:
            raise ValueError("nonce")
        target = request.url.path + ("?" + request.url.query if request.url.query else "")
        if claims["method"] != request.method or claims["target"] != target:
            raise ValueError("target")
        if not hmac.compare_digest(claims["body_sha256"], hashlib.sha256(body).hexdigest()):
            raise ValueError("body")
        if not request.url.path.startswith("/api/v1/"):
            raise ValueError("route")
        path = request.url.path[len("/api/v1"):]
        patterns = READS if request.method == "GET" else WRITES.get(request.method, [])
        if not any(re.fullmatch(pattern, path) for pattern in patterns):
            raise ValueError("scope")
        if (set(request.query_params) - QUERY_KEYS
                or (request.method != "GET" and request.url.query)):
            raise ValueError("query")
        if len(body) > 22 * 1024 * 1024:
            raise ValueError("size")
        return claims
    except (jwt.PyJWTError, ValueError, TypeError, KeyError, AttributeError) as exc:
        raise AuthError("Invalid or out-of-scope Site request.") from exc


async def reserve_nonce(container: Container, claims: dict[str, Any]) -> None:
    # A separate committed transaction survives exceptions/rollback in the
    # business request: an uncertain external write must never be replayed.
    async with container.session_factory() as session:
        await session.execute(text("DELETE FROM sites_request_nonces WHERE expires_at < :now"),
                              {"now": int(time.time()) - 5})
        result = await session.execute(
            text("INSERT INTO sites_request_nonces(jti,expires_at) VALUES(:jti,:exp) "
                 "ON CONFLICT(jti) DO NOTHING RETURNING jti"),
            {"jti": claims["jti"], "exp": claims["exp"]},
        )
        inserted = result.scalar_one_or_none()
        await session.commit()
        if inserted is None:
            raise AuthError("This Site request was already used. Check the source before retrying.")
