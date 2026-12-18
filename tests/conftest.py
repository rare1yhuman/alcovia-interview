import json
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.repository import DATA_DIR, Repository

Call = Callable[..., dict[str, Any]]
SAMPLES = json.loads((DATA_DIR / "sample_calls.json").read_text(encoding="utf-8"))
ROLES = {"ST": "teen", "P": "parent", "C": "coach"}


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    """A freshly started app whose log goes to a temporary file."""
    with TestClient(app) as test_client:
        app.state.repo.log_path = tmp_path / "actions_log.jsonl"
        yield test_client


@pytest.fixture
def repo(client: TestClient) -> Repository:
    return app.state.repo


@pytest.fixture
def call(client: TestClient) -> Call:
    """call("list_sessions", "P012", student_id="ST012") sends one tool request."""

    def send(tool: str, caller_id: str, **args: Any) -> dict[str, Any]:
        role = ROLES[caller_id.rstrip("0123456789")]
        body = {"caller_id": caller_id, "role": role, "args": args}
        return client.post(f"/tools/{tool}", json=body).json()

    return send


@pytest.fixture
def log(repo: Repository) -> Callable[[], list[dict[str, Any]]]:
    """Read every entry in the action log."""

    def read() -> list[dict[str, Any]]:
        if not repo.log_path.exists():
            return []
        lines = repo.log_path.read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines]

    return read


def code(response: dict[str, Any]) -> str:
    """The error code of a refusal. Fails if the call succeeded or leaked data."""
    assert response["ok"] is False
    assert set(response) == {"ok", "error"}
    assert set(response["error"]) == {"code", "message"}
    return response["error"]["code"]
