from __future__ import annotations

from abc import ABC, abstractmethod

from app.domain.entities import TrelloBoard


class TrelloPort(ABC):
    """Read-only access to the owner's Trello board (single account, API
    key + token from settings — not per-user OAuth)."""

    @abstractmethod
    async def get_board(self) -> TrelloBoard | None:
        """`None` means Trello isn't configured."""
        raise NotImplementedError
