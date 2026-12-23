from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class TrelloChecklistItemView(BaseModel):
    id: str = ""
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


class TrelloTaskRequest(BaseModel):
    ref: str = Field(..., pattern=r"^(card|list):[0-9a-f]{24}$")
    name: str = Field(..., min_length=1, max_length=500); due_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$"); client_name: str | None = Field(default=None, max_length=200)


class TrelloCardUpdateRequest(BaseModel):
    expected_last_activity: datetime | None = Field(...)
    name: str | None = Field(default=None, min_length=1, max_length=500)
    due: datetime | None = None
    complete: bool | None = None


class TrelloItemUpdateRequest(BaseModel):
    expected_last_activity: datetime | None = Field(...)
    name: str | None = Field(default=None, min_length=1, max_length=500)
    complete: bool | None = None
