from __future__ import annotations

from abc import ABC, abstractmethod

from app.domain.entities import TrelloBoard, TrelloCard


class TrelloPort(ABC):
    """Read-only access to the owner's Trello board (single account, API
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
