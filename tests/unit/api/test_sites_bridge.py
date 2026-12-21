import shutil
import subprocess

import pytest
from fastapi.testclient import TestClient


def test_bridge_shell_has_no_data_and_disallows_embedding(client: TestClient) -> None:
    response = client.get("/sites/connect")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
    assert "connect-src 'self'" in response.headers["content-security-policy"]
    assert 'src="/static/sites-bridge.js"' in response.text
    assert "idea_os_session" not in response.text


def test_bridge_does_not_authenticate_protected_data(client: TestClient) -> None:
    client.get("/sites/connect")
    assert client.get("/api/v1/clients").status_code == 401


def test_bridge_channel_guards() -> None:
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node is not installed")
    subprocess.run([node, "tests/unit/sites_bridge.cjs"], check=True, timeout=20)


def test_archive_requires_named_confirmation_and_current_card(client: TestClient) -> None:
    from datetime import UTC, datetime
    from unittest.mock import AsyncMock

    from app.domain.entities import TrelloBoard, TrelloList
    from tests.conftest import make_trello_card
    from tests.unit.api.test_trello_tasks_api import CARD, LIST, _install

    trello = _install(client)
    card = make_trello_card(CARD)
    trello.cards[CARD] = card
    trello.get_board = AsyncMock(return_value=TrelloBoard(  # type: ignore[method-assign]
        id="board", name="Board", url="https://trello.com/b/board",
        lists=[TrelloList(id=LIST, name="Tasks", cards=[card])], fetched_at=datetime.now(UTC),
    ))
    trello.archive_card = AsyncMock(return_value=True)  # type: ignore[method-assign]
    path = f"/api/v1/sites/projects/trello/{CARD}/remove"
    payload = {"confirmed_name": card.name, "expected_revision": None}
    assert client.post(path, json=payload).status_code == 422
    assert client.post(path, json={**payload, "confirmed": False}).status_code == 422
    assert client.post(path, json={**payload, "confirmed": True,
                                   "confirmed_name": "different"}).status_code == 409
    assert client.post(path, json={**payload, "confirmed": True,
                                   "expected_revision": "2026-12-21T00:00:00Z"}).status_code == 409
    assert client.post(path.replace(CARD, "c" * 24),
                       json={**payload, "confirmed": True}).status_code == 404
    trello.archive_card.assert_not_awaited()
    assert client.post(path, json={**payload, "confirmed": True}).status_code == 200
    trello.archive_card.assert_awaited_once_with(CARD)


def test_native_removal_checks_owner_and_revision(client: TestClient) -> None:
    import uuid
    from datetime import UTC, datetime
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from app.interfaces.api.dependencies import get_request_scope
    from tests.unit.api.test_trello_tasks_api import _USER, _install

    _install(client)
    project_id = uuid.uuid4()
    revision = datetime.now(UTC)
    project = SimpleNamespace(id=project_id, user_id=uuid.uuid4(),
                              name="Project", updated_at=revision)
    manager = SimpleNamespace(get_or_raise=AsyncMock(return_value=project), delete=AsyncMock())
    client.app.dependency_overrides[get_request_scope] = lambda: SimpleNamespace(  # type: ignore[attr-defined]
        manage_projects=manager
    )
    path = f"/api/v1/sites/projects/native/{project_id}/remove"
    body = {"confirmed": True, "confirmed_name": "Project",
            "expected_revision": revision.isoformat()}
    assert client.post(path, json=body).status_code == 404
    project.user_id = _USER.id
    assert client.post(path, json={**body, "confirmed_name": "stale"}).status_code == 409
    manager.delete.assert_not_awaited()
    assert client.post(path, json=body).status_code == 200
    manager.delete.assert_awaited_once_with(project_id)
