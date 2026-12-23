"""Dashboard tasks section — the owner's Trello board. Trello is the single
source of truth for tasks; this goes straight to the Trello client,
bypassing the LLM tool-call loop. The only write is adding a client task."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from app.core.container import Container, RequestScopedServices
from app.domain.entities import TrelloBoard, TrelloCard, User
from app.interfaces.api.dependencies import get_container, get_current_user, get_request_scope
from app.interfaces.api.schemas.trello import (
    TrelloBoardView,
    TrelloCardUpdateRequest,
    TrelloCardView,
    TrelloChecklistItemView,
    TrelloChecklistView,
    TrelloItemUpdateRequest,
    TrelloListView,
    TrelloTaskRequest,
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
                                    TrelloChecklistItemView(
                                        id=item.id, name=item.name, complete=item.complete
                                    )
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


@router.post("/tasks", status_code=201)
async def add_task(
    body: TrelloTaskRequest,
    _user: User = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> dict[str, str]:
    """A client's new task: a checklist item on their linked card, or a new
    card when the link is a whole list."""
    kind, target_id = body.ref.split(":", 1)
    name = body.name.strip()
    trello = container.trello_client
    if kind == "card":
        ok = await trello.add_checklist_item(target_id, f"{name} · {body.due_date[8:10]}.{body.due_date[5:7]}.{body.due_date[:4]}" if body.due_date else name)
    else:
        ok = await trello.create_card(target_id, name) is not None
    if not ok:
        raise HTTPException(status_code=503, detail="Trello is not configured")
    await _create_dated_local_task(container, _user, body, name) if body.due_date else None; return {"status": "created"}


async def _editable_card(container: Container, card_id: str) -> TrelloCard:
    # An owner token must not become an arbitrary-board Trello proxy.
    board = await container.trello_client.get_board()
    if board is None:
        raise HTTPException(status_code=503, detail="Trello is not configured")
    if not any(card.id == card_id for lst in board.lists for card in lst.cards):
        raise HTTPException(status_code=404, detail="Card is not on the configured board")
    card = await container.trello_client.get_card(card_id)
    if card is None:
        raise HTTPException(status_code=404, detail="Card no longer exists")
    return card


@router.patch("/cards/{card_id}")
async def update_card(
    card_id: str,
    body: TrelloCardUpdateRequest,
    _user: User = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> dict[str, str]:
    if body.name is not None and not body.name.strip():
        raise HTTPException(status_code=422, detail="Name cannot be blank")
    card = await _editable_card(container, card_id)
    if card.last_activity != body.expected_last_activity:
        raise HTTPException(status_code=409, detail="Card changed; refresh before saving")
    if not (body.model_fields_set - {"expected_last_activity"}):
        raise HTTPException(status_code=422, detail="No changes supplied")
    ok = await container.trello_client.update_card(
        card_id, name=body.name.strip() if body.name else None, due=body.due,
        clear_due="due" in body.model_fields_set and body.due is None,
        complete=body.complete,
    )
    if not ok:
        raise HTTPException(status_code=503, detail="Trello update did not complete")
    return {"status": "updated"}


@router.patch("/cards/{card_id}/items/{item_id}")
async def update_item(
    card_id: str,
    item_id: str,
    body: TrelloItemUpdateRequest,
    _user: User = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> dict[str, str]:
    if body.name is not None and not body.name.strip():
        raise HTTPException(status_code=422, detail="Name cannot be blank")
    card = await _editable_card(container, card_id)
    if card.last_activity != body.expected_last_activity:
        raise HTTPException(status_code=409, detail="Card changed; refresh before saving")
    if not any(item.id == item_id for checklist in card.checklists for item in checklist.items):
        raise HTTPException(status_code=404, detail="Checklist item does not belong to this card")
    if not (body.model_fields_set - {"expected_last_activity"}):
        raise HTTPException(status_code=422, detail="No changes supplied")
    ok = await container.trello_client.update_checklist_item(
        card_id, item_id, name=body.name.strip() if body.name else None, complete=body.complete,
    )
    if not ok:
        raise HTTPException(status_code=503, detail="Trello update did not complete")
    return {"status": "updated"}

async def _create_dated_local_task(container, user, body, name):
    from datetime import datetime, time
    from zoneinfo import ZoneInfo

    due = datetime.combine(datetime.fromisoformat(body.due_date).date(), time(9, 0), tzinfo=ZoneInfo("Asia/Jerusalem"))
    title = f"{body.client_name}: {name}" if body.client_name else name
    return await container.trello_tasks.create_card_task(user.id, title, due) if hasattr(container, "trello_tasks") else await _create_with_session(container, user, title, due)

async def _create_with_session(container, user, title, due):
    async with container.session_factory() as session:
        scope = container.build_request_scope(session)
        result = await scope.trello_tasks.create_card_task(user.id, title, due)
        await session.commit()
        return result
