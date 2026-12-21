from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.ports.client_repository import ClientRepositoryPort
from app.core.exceptions import ConflictError, NotFoundError
from app.domain.entities import Client, ClientEngagement, ClientStatus
from app.infrastructure.db.models import ClientModel, DealModel


class SqlAlchemyClientRepository(ClientRepositoryPort):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, user_id: uuid.UUID, name: str) -> Client:
        row = ClientModel(user_id=user_id, name=name)
        self._session.add(row)
        await self._session.flush()
        await self._session.refresh(row)
        return self._to_entity(row)

    async def list_by_user(self, user_id: uuid.UUID) -> list[Client]:
        stmt = (
            select(ClientModel)
            .where(ClientModel.user_id == user_id)
            .order_by(ClientModel.created_at.desc())
        )
        rows = (await self._session.scalars(stmt)).all()
        return [self._to_entity(row) for row in rows]

    async def get(self, client_id: uuid.UUID) -> Client | None:
        row = await self._session.get(ClientModel, client_id)
        return self._to_entity(row) if row else None

    async def update(
        self,
        client_id: uuid.UUID,
        *,
        name: str | None = None,
        email: str | None = None,
        phone: str | None = None,
        notes: str | None = None,
        logo_file_id: str | None = None,
        trello_ref: str | None = None,
        status: ClientStatus | None = None,
        engagement: str | None = None,
    ) -> Client:
        row = await self._session.get(ClientModel, client_id)
        if row is None:
            raise NotFoundError("Client not found", details={"client_id": str(client_id)})
        if name is not None:
            row.name = name
        if email is not None:
            row.email = email
        if phone is not None:
            row.phone = phone
        if notes is not None:
            row.notes = notes
        if logo_file_id is not None:
            row.logo_file_id = logo_file_id
        if trello_ref is not None:
            row.trello_ref = trello_ref or None
        if status is not None:
            row.status = ClientStatus(status).value
        if engagement is not None:
            row.engagement = ClientEngagement(engagement).value if engagement else None
        await self._session.flush()
        await self._session.refresh(row)
        return self._to_entity(row)

    async def delete(self, client_id: uuid.UUID) -> None:
        row = await self._session.get(ClientModel, client_id)
        if row is None:
            raise NotFoundError("Client not found", details={"client_id": str(client_id)})
        # GROWTH deals keep financial history; deleting their client would
        # orphan payments. Archive the deals / keep the client instead.
        deals = await self._session.scalar(
            select(func.count()).select_from(DealModel).where(DealModel.client_id == client_id)
        )
        if deals:
            raise ConflictError(
                "ללקוח יש עסקאות עם היסטוריה כספית ולכן אי אפשר למחוק אותו.",
                details={"client_id": str(client_id), "deals": int(deals)},
            )
        await self._session.delete(row)
        await self._session.flush()

    async def count(self, user_id: uuid.UUID) -> int:
        stmt = select(func.count()).select_from(ClientModel).where(ClientModel.user_id == user_id)
        return (await self._session.scalar(stmt)) or 0

    @staticmethod
    def _to_entity(row: ClientModel) -> Client:
        return Client(
            id=row.id,
            user_id=row.user_id,
            name=row.name,
            created_at=row.created_at,
            email=row.email,
            phone=row.phone,
            notes=row.notes,
            logo_file_id=row.logo_file_id,
            trello_ref=row.trello_ref,
            status=ClientStatus(row.status),
            engagement=ClientEngagement(row.engagement) if row.engagement else None,
        )
