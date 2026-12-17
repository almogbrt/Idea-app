"""Thin wrapper around the Google Sheets v4 API for this agent's needs."""

from __future__ import annotations

import uuid
from typing import Any, cast

from app.agents._shared import call_google_api
from app.infrastructure.google.api_client_factory import GoogleApiClientFactory


class SheetsClient:
    def __init__(self, google_clients: GoogleApiClientFactory) -> None:
        self._google_clients = google_clients

    async def read_range(
        self,
        user_id: uuid.UUID,
        spreadsheet_id: str,
        cell_range: str,
        value_render_option: str = "FORMATTED_VALUE",
    ) -> list[list[Any]]:
        service = await self._google_clients.sheets(user_id)
        response = await call_google_api(
            lambda: service.spreadsheets()
            .values()
            .get(
                spreadsheetId=spreadsheet_id,
                range=cell_range,
                valueRenderOption=value_render_option,
            )
            .execute(),
            action="sheets.values.get",
            retries=2,
        )
        return cast(list[list[Any]], response.get("values", []))

    async def read_ranges(
        self,
        user_id: uuid.UUID,
        spreadsheet_id: str,
        cell_ranges: list[str],
        value_render_option: str = "FORMATTED_VALUE",
    ) -> list[list[list[Any]]]:
        """Reads several ranges in one request (one quota unit instead of N).
        A range on a missing tab fails the whole request."""
        service = await self._google_clients.sheets(user_id)
        response = await call_google_api(
            lambda: service.spreadsheets()
            .values()
            .batchGet(
                spreadsheetId=spreadsheet_id,
                ranges=cell_ranges,
                valueRenderOption=value_render_option,
            )
            .execute(),
            action="sheets.values.batch_get",
            retries=2,
        )
        value_ranges = response.get("valueRanges", [])
        padded = value_ranges + [{}] * (len(cell_ranges) - len(value_ranges))
        return [cast(list[list[Any]], vr.get("values", [])) for vr in padded]

    async def write_range(
        self, user_id: uuid.UUID, spreadsheet_id: str, cell_range: str, values: list[list[str]]
    ) -> dict[str, Any]:
        service = await self._google_clients.sheets(user_id)
        result: dict[str, Any] = await call_google_api(
            lambda: service.spreadsheets()
            .values()
            .update(
                spreadsheetId=spreadsheet_id,
                range=cell_range,
                valueInputOption="USER_ENTERED",
                body={"values": values},
            )
            .execute(),
            action="sheets.values.update",
        )
        return result

    async def append_row(
        self, user_id: uuid.UUID, spreadsheet_id: str, cell_range: str, values: list[str]
    ) -> dict[str, Any]:
        service = await self._google_clients.sheets(user_id)
        result: dict[str, Any] = await call_google_api(
            lambda: service.spreadsheets()
            .values()
            .append(
                spreadsheetId=spreadsheet_id,
                range=cell_range,
                valueInputOption="USER_ENTERED",
                insertDataOption="INSERT_ROWS",
                body={"values": [values]},
            )
            .execute(),
            action="sheets.values.append",
        )
        return result

    async def create_spreadsheet(self, user_id: uuid.UUID, title: str) -> dict[str, Any]:
        service = await self._google_clients.sheets(user_id)
        result: dict[str, Any] = await call_google_api(
            lambda: service.spreadsheets()
            .create(body={"properties": {"title": title}}, fields="spreadsheetId,spreadsheetUrl")
            .execute(),
            action="sheets.spreadsheets.create",
        )
        return result
