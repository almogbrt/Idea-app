"""WhatsApp inbox screen endpoint: the logged client messages, newest first.

Unlike the webhook (called by Meta, HMAC-authenticated), this is read by
the signed-in owner from the dashboard, so it uses the same
`idea_os_session` cookie auth as the workspace endpoints
(`get_current_user`) and only ever returns that user's messages.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.core.container import RequestScopedServices
from app.domain.entities import User
from app.interfaces.api.dependencies import get_current_user, get_request_scope
from app.interfaces.api.schemas.whatsapp import WhatsAppMessageView

router = APIRouter(prefix="/whatsapp", tags=["whatsapp"])


@router.get("/inbox", response_model=list[WhatsAppMessageView])
async def whatsapp_inbox(
    limit: int = Query(default=100, ge=1, le=500),
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> list[WhatsAppMessageView]:
    messages = await scope.manage_whatsapp_messages.list_inbox(user.id, limit=limit)
    return [
        WhatsAppMessageView(
            id=m.id,
            phone_number=m.phone_number,
            direction=m.direction,
            content=m.content,
            created_at=m.created_at,
        )
        for m in messages
    ]
