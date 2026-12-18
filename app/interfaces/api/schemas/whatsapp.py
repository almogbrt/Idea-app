from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel

from app.domain.entities import WhatsAppDirection


class WhatsAppMessageView(BaseModel):
    id: uuid.UUID
    phone_number: str
    direction: WhatsAppDirection
    content: str
    created_at: datetime
