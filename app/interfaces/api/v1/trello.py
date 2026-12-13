"""Dashboard tasks section — the owner's Trello board, read-only. Trello is
the single source of truth for tasks; this goes straight to the Trello
client, bypassing the LLM tool-call loop."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from app.core.container import Container
from app.domain.entities import TrelloBoard, User
from app.interfaces.api.dependencies import get_container, get_current_user
from app.interfaces.api.schemas.trello import (
    TrelloBoardView,
    TrelloCardView,
    TrelloChecklistItemView,
    TrelloChecklistView,
    TrelloListView,
)

router = APIRouter(prefix="/trello", tags=["trello"])


def _board_view(board: TrelloBoard) -> TrelloBoardView:
    return TrelloBoardView(
        id=board.id,
        name=board.name,
        url=board.url,
        fetched_at=board.fetched_at,
        lists=[
            TrelloListView(
                id=lst.id,
                name=lst.name,
                cards=[
                    TrelloCardView(
                        id=card.id,
                        name=card.name,
                        url=card.url,
                        due=card.due,
                        due_complete=card.due_complete,
                        labels=card.labels,
                        last_activity=card.last_activity,
                        checklists=[
                            TrelloChecklistView(
                                name=checklist.name,
                                items=[
                                    TrelloChecklistItemView(name=item.name, complete=item.complete)
                                    for item in checklist.items
                                ],
                            )
                            for checklist in card.checklists
                        ],
                    )
                    for card in lst.cards
                ],
            )
            for lst in board.lists
        ],
    )


@router.get("/board", response_model=TrelloBoardView | None)
async def get_board(
    _user: User = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> TrelloBoardView | None:
    board = await container.trello_client.get_board()
    return _board_view(board) if board else None


@router.get("/status")
async def get_status(
    _user: User = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> dict[str, Any]:
    """Connection check: credential shape (never the values) and the status
    Trello returns for the account and the board."""
    return await container.trello_client.diagnose()
