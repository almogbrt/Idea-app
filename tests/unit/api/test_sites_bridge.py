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
