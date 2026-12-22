from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime

from app.domain.entities import TrelloBoard, TrelloCard, TrelloList


class TrelloPort(ABC):
    """Access to the owner's Trello board (single account, API
    key + token from settings — not per-user OAuth)."""

    @abstractmethod
    async def get_board(self) -> TrelloBoard | None:
        """`None` means Trello isn't configured."""
        raise NotImplementedError

    @abstractmethod
    async def get_card(self, card_id: str) -> TrelloCard | None:
        """`None` means Trello isn't configured or the card doesn't exist."""
        raise NotImplementedError

    @abstractmethod
    async def complete_card(self, card_id: str) -> bool:
        """Marks the card complete (Almog's Butler rule then archives it).
        Returns False when Trello isn't configured."""
        raise NotImplementedError

    @abstractmethod
    async def create_card(
        self, list_id: str, name: str, description: str = "", due: str | None = None
    ) -> TrelloCard | None:
        """Creates a card at the bottom of the list. `None` when Trello isn't
        configured."""
        raise NotImplementedError

    @abstractmethod
    async def move_card(self, card_id: str, list_id: str) -> bool:
        """Moves the card to another list on the board."""
        raise NotImplementedError

    @abstractmethod
    async def archive_card(self, card_id: str) -> bool:
        """Archives (closes) the card — never deletes it."""
        raise NotImplementedError

    @abstractmethod
    async def create_list(self, name: str) -> TrelloList | None:
        """Adds a list at the right end of the board. `None` when Trello
        isn't configured."""
        raise NotImplementedError

    @abstractmethod
    async def add_checklist_item(self, card_id: str, name: str) -> bool:
        """Adds an item to the card's first checklist (creating a "משימות"
        checklist when the card has none). False when not configured."""
        raise NotImplementedError

    @abstractmethod
    async def complete_checklist_item(self, card_id: str, item_id: str) -> bool:
        """Marks one checklist item on the card complete. False when not
        configured."""
        raise NotImplementedError

    async def update_card(
        self, card_id: str, *, name: str | None = None, due: datetime | None = None,
        clear_due: bool = False, complete: bool | None = None,
    ) -> bool:
        """Update fields without deleting or moving the card."""
        return False

    async def update_checklist_item(
        self, card_id: str, item_id: str, *, name: str | None = None,
        complete: bool | None = None,
    ) -> bool:
        """Update an existing item; never delete it."""
        return False

    async def delete_card(self, card_id: str) -> bool:
        """Permanently deletes the card. Returns False when Trello isn't
        configured or deletion is unsupported (caller may archive instead)."""
        return False
