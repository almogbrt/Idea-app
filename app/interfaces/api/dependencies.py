"""FastAPI dependency wiring: per-request DB session, container access, current user."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from typing import cast

from fastapi import Cookie, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.container import Container, RequestScopedServices
from app.core.exceptions import AuthError
from app.core.security import TokenType
from app.domain.entities import User
from app.infrastructure.db.repositories.user_repository import SqlAlchemyUserRepository

SESSION_COOKIE_NAME = "idea_os_session"


def get_container(request: Request) -> Container:
    return cast(Container, request.app.state.container)


async def get_db_session(
    container: Container = Depends(get_container),
) -> AsyncIterator[AsyncSession]:
    async with container.session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


def get_request_scope(
    session: AsyncSession = Depends(get_db_session),
    container: Container = Depends(get_container),
) -> RequestScopedServices:
    return container.build_request_scope(session)


async def get_current_user(
    request: Request,
    session: AsyncSession = Depends(get_db_session),
    container: Container = Depends(get_container),
    idea_os_session: str | None = Cookie(default=None),
) -> User:
    authorization = request.headers.get("authorization")
    if authorization:
        from app.infrastructure.sites_service_auth import (
            OWNER_EMAIL,
            reserve_nonce,
            verify_request_token,
        )

        if not authorization.startswith("Bearer "):
            raise AuthError("Invalid Site authorization.")
        site_claims = verify_request_token(request, authorization[7:], await request.body())
        owners = [user for user in await SqlAlchemyUserRepository(session).list_all()
                  if user.email.lower() == OWNER_EMAIL]
        if len(owners) != 1 or (container.settings.owner_email
                              and container.settings.owner_email.lower() != OWNER_EMAIL):
            raise AuthError("The configured Site owner is unavailable.")
        if request.method != "GET":
            if request.url.path == "/api/v1/trello/tasks":
                import json

                try:
                    body = json.loads(await request.body())
                except (ValueError, TypeError) as exc:
                    raise AuthError("Invalid task request.") from exc
                if not isinstance(body, dict):
                    raise AuthError("Invalid task request.")
                ref = str(body.get("ref", ""))
                board = await container.trello_client.get_board()
                business_lists = {
                    "6af5e5ab1ed914a011761eab", "6af5e5abda69e751db4ccfa6",
                    "6af5e5aac1672fa05fd3f1c3", "6b03d878ab17c7b959c623a0",
                }
                targets: set[str] = set() if board is None else {
                    *("list:" + lst.id for lst in board.lists if lst.id in business_lists),
                    *("card:" + card.id for lst in board.lists if lst.id in business_lists
                      for card in lst.cards),
                }
                if ref not in targets:
                    raise AuthError("Task target is not on the configured board.")
            await reserve_nonce(container, site_claims)
        return owners[0]
    if not idea_os_session:
        raise AuthError("Not authenticated. Please sign in with Google.")

    claims = container.session_tokens.verify(idea_os_session, expected_type=TokenType.ACCESS)
    user = await SqlAlchemyUserRepository(session).get_by_id(uuid.UUID(claims.user_id))
    if user is None:
        raise AuthError("Session refers to a user that no longer exists.")
    return user
