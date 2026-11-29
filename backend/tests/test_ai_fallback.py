"""Story #162: fallback when the AI service is unavailable (AI client forced to time out / fail)."""
import time

import httpx
import pytest

from ai import client as ai_client
from routers import ai_requests
from tests.conftest import FakeSupabase


@pytest.fixture
def fake_db(monkeypatch):
    fake = FakeSupabase()
    monkeypatch.setattr("routers.ai_requests.get_supabase", lambda: fake)
    return fake


def test_httpx_timeout_returns_fallback_and_is_logged(client, fake_db, monkeypatch):
    def timeout(q, **kw):
        raise httpx.ReadTimeout("too slow")

    monkeypatch.setattr(ai_client, "ask_model", timeout)

    res = client.post("/ai-requests", json={"question": "מה שעות הפתיחה?"})

    assert res.status_code == 201  # not an error page: the UI shows the message
    body = res.json()
    assert body["status"] == "timeout"
    assert "10 שניות" in body["answer"]
    row = fake_db.data["ai_requests"][0]
    assert row["status"] == "timeout"
    assert "ReadTimeout" in row["error"]


def test_slow_model_is_cut_off_at_the_deadline(client, fake_db, monkeypatch):
    monkeypatch.setattr(ai_requests, "AI_TIMEOUT_SECONDS", 0.2)  # 10 s in real life
    monkeypatch.setattr(ai_client, "ask_model", lambda q, **kw: time.sleep(1) or "late answer")

    start = time.perf_counter()
    res = client.post("/ai-requests", json={"question": "שאלה"})
    elapsed = time.perf_counter() - start

    assert elapsed < 0.9
    assert res.json()["status"] == "timeout"
    assert fake_db.data["ai_requests"][0]["status"] == "timeout"


def test_model_called_with_10_second_timeout(client, fake_db, monkeypatch):
    seen = {}

    def fake_ask(q, timeout=None):
        seen["timeout"] = timeout
        return "תשובה"

    monkeypatch.setattr(ai_client, "ask_model", fake_ask)
    client.post("/ai-requests", json={"question": "שאלה"})
    assert seen["timeout"] == 10


@pytest.mark.parametrize(
    "exc",
    [ai_client.AIError("Gemini returned HTTP 500"), ConnectionError("network down"), RuntimeError()],
)
def test_ai_failure_returns_friendly_error_and_is_logged(client, fake_db, monkeypatch, exc):
    def fail(q, **kw):
        raise exc

    monkeypatch.setattr(ai_client, "ask_model", fail)

    res = client.post("/ai-requests", json={"question": "שאלה"})

    assert res.status_code == 201
    body = res.json()
    assert body["status"] == "error"
    assert "העוזר אינו זמין" in body["answer"]
    row = fake_db.data["ai_requests"][0]
    assert row["status"] == "error"
    assert row["error"]


def test_real_client_timeout_is_raised(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")

    def slow_post(*a, **kw):
        raise httpx.ConnectTimeout("no connection")

    monkeypatch.setattr(ai_client.httpx, "post", slow_post)
    with pytest.raises(httpx.TimeoutException):
        ai_client.ask_model("שאלה", timeout=10)
