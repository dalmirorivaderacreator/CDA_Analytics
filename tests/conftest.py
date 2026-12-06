import json
import os
import sqlite3
import tempfile
from pathlib import Path
from types import SimpleNamespace
from typing import Any

# Must be set before `app` is imported so the DB engine uses a throwaway file.
_tmp = tempfile.mkdtemp()
DB_FILE = Path(_tmp) / "test.db"
os.environ["DB_URL"] = f"sqlite+aiosqlite:///{DB_FILE}"
os.environ["GROQ_API_KEY"] = "test-key-not-used"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.config import Settings  # noqa: E402
from app.main import app  # noqa: E402
from app.services.groq_service import GroqService, get_groq_service  # noqa: E402


class FakeGroq:
    """Stand-in for GroqService: records calls, returns queued canned responses."""

    def __init__(self, responses: list[dict[str, Any]] | None = None):
        self.responses = list(responses or [])
        self.calls: list[dict[str, str]] = []

    async def complete_json(
        self, *, system_prompt: str, user_prompt: str, temperature=None, purpose="unspecified"
    ):
        self.calls.append({"system": system_prompt, "user": user_prompt})
        if not self.responses:
            raise AssertionError("LLM was called but no canned response was queued")
        return self.responses.pop(0)


class FakeSDKClient:
    """Stand-in for `groq.AsyncGroq` (SDK level), to exercise the real GroqService."""

    def __init__(self, script: list[Any]):
        self.script = list(script)  # items: dict (JSON payload) or an Exception to raise
        self.calls = 0
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    async def _create(self, **_: Any):
        self.calls += 1
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(item)))],
            usage=SimpleNamespace(prompt_tokens=120, completion_tokens=80, total_tokens=200),
        )


def make_service(script: list[Any], max_retries: int = 2) -> tuple[GroqService, FakeSDKClient]:
    sdk = FakeSDKClient(script)
    settings = Settings(groq_api_key="x", groq_max_retries=max_retries)
    return GroqService(settings=settings, client=sdk), sdk  # type: ignore[arg-type]


def query_db(sql: str, params: tuple = ()) -> list[tuple]:
    """Read the throwaway app database used by the test session."""
    con = sqlite3.connect(DB_FILE)
    try:
        return con.execute(sql, params).fetchall()
    finally:
        con.close()


@pytest.fixture
def fake_groq() -> FakeGroq:
    return FakeGroq()


@pytest.fixture
def client(fake_groq: FakeGroq):
    app.dependency_overrides[get_groq_service] = lambda: fake_groq
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def client_with_service():
    """Factory: client wired to a real GroqService backed by a scripted fake SDK client."""

    def _make(script: list[Any], max_retries: int = 2):
        service, sdk = make_service(script, max_retries)
        app.dependency_overrides[get_groq_service] = lambda: service
        return TestClient(app), sdk

    yield _make
    app.dependency_overrides.clear()
