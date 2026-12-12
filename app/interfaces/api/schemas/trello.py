from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class TrelloChecklistItemView(BaseModel):
    name: str
    complete: bool


class TrelloChecklistView(BaseModel):
    name: str
    items: list[TrelloChecklistItemView]


class TrelloCardView(BaseModel):
    id: str
    name: str
    url: str
    due: datetime | None
    due_complete: bool
    labels: list[str]
    checklists: list[TrelloChecklistView]
    last_activity: datetime | None


class TrelloListView(BaseModel):
    id: str
    name: str
    cards: list[TrelloCardView]


class TrelloBoardView(BaseModel):
    id: str
    name: str
    url: str
    lists: list[TrelloListView]
    fetched_at: datetime
