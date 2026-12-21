"""Live marketing-plan sync.

The IDEA content space (Muse) is the source of truth for scheduled
publications. A scheduled pusher transforms its state and POSTs a signed
snapshot here every few minutes; the marketing screen reads the latest
snapshot from the database instead of a static file baked into the image,
so schedule changes appear without a redeploy.

Authentication for the push is an Ed25519 signature (same pattern as the
Sites bridge): the pusher holds the private key, IDEA OS only knows the
public key (``MARKETING_SYNC_PUBLIC_KEY``, base64 raw 32 bytes). The signed
message is ``"<unix-timestamp>.<raw-body>"``; timestamps older than five
minutes are rejected to prevent replay. No shared secret ever travels.
"""

from __future__ import annotations

import base64
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from fastapi import APIRouter, Depends, Header, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.exceptions import AuthError
from app.core.logging import get_logger
from app.domain.entities import User
from app.infrastructure.db.models import MarketingPlanSnapshotModel
from app.interfaces.api.dependencies import get_current_user, get_db_session

logger = get_logger(__name__)

router = APIRouter(tags=["marketing"])

_MAX_SKEW_SECONDS = 300
_STATIC_FALLBACK = (
    Path(__file__).resolve().parents[2] / "web" / "static" / "marketing-plan.json"
)


class MarketingItem(BaseModel):
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    time: str = Field(pattern=r"^\d{2}:\d{2}$")
    title: str = Field(min_length=1, max_length=300)
    format: str = Field(max_length=50)
    mediaCount: int = Field(ge=0, le=100)
    autoPublish: bool
    note: str = Field(default="", max_length=300)
    status: str = Field(default="scheduled", max_length=30)
    targets: str = Field(default="", max_length=300)


class MarketingPlanPayload(BaseModel):
    source: str = Field(default="מרחב IDEA תוכן ושיווק", max_length=200)
    syncedAt: str = Field(max_length=50)
    items: list[MarketingItem] = Field(max_length=200)


def verify_signature(
    public_key_b64: str, timestamp: str, signature_b64: str, body: bytes
) -> None:
    """Raise AuthError unless the Ed25519 signature is fresh and valid."""
    try:
        ts = int(timestamp)
    except (TypeError, ValueError):
        raise AuthError("Missing or invalid sync timestamp.") from None
    if abs(time.time() - ts) > _MAX_SKEW_SECONDS:
        raise AuthError("Sync timestamp is stale.")
    try:
        public_key = Ed25519PublicKey.from_public_bytes(
            base64.b64decode(public_key_b64, validate=True)
        )
        signature = base64.b64decode(signature_b64, validate=True)
        public_key.verify(signature, f"{ts}.".encode() + body)
    except (ValueError, InvalidSignature):
        raise AuthError("Invalid sync signature.") from None


@router.post("/internal/marketing-plan")
async def push_marketing_plan(
    request: Request,
    x_sync_timestamp: str = Header(default="", alias="X-Sync-Timestamp"),
    x_sync_signature: str = Header(default="", alias="X-Sync-Signature"),
    settings: Settings = Depends(get_settings),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    if not settings.marketing_sync_public_key:
        raise AuthError("Marketing sync is not configured.")
    body = await request.body()
    verify_signature(
        settings.marketing_sync_public_key, x_sync_timestamp, x_sync_signature, body
    )
    payload = MarketingPlanPayload.model_validate_json(body)
    data = payload.model_dump()
    row = await session.get(MarketingPlanSnapshotModel, 1)
    if row is None:
        session.add(
            MarketingPlanSnapshotModel(
                id=1, payload=data, synced_at=datetime.now(UTC)
            )
        )
    else:
        row.payload = data
        row.synced_at = datetime.now(UTC)
    await session.flush()
    logger.info("marketing_plan_synced", items=len(payload.items))
    return {"ok": True, "items": len(payload.items), "syncedAt": payload.syncedAt}


@router.get("/marketing-plan")
async def get_marketing_plan(
    _user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    row = await session.get(MarketingPlanSnapshotModel, 1)
    if row is not None:
        return dict(row.payload)
    # Before the first push (or if the table is empty) serve the snapshot
    # bundled with the image so the screen is never blank.
    try:
        return dict(json.loads(_STATIC_FALLBACK.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return {"source": "מרחב IDEA תוכן ושיווק", "syncedAt": "", "items": []}
