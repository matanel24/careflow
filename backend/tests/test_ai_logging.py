from ai.logger import log_ai_request
from tests.conftest import FakeSupabase


def use_fake_db(monkeypatch, fake):
    monkeypatch.setattr("routers.ai_requests.get_supabase", lambda: fake)


def test_every_request_saves_one_log_row(client, monkeypatch):
    fake = FakeSupabase()
    use_fake_db(monkeypatch, fake)

    res = client.post("/ai-requests", json={"question": "מה שעות הפתיחה?", "user_name": "דנה"})

    assert res.status_code == 201
    inserts = [c for c in fake.calls if c.get("action") == "insert"]
    assert len(inserts) == 1
    row = inserts[0]["payload"]
    assert inserts[0]["table"] == "ai_requests"
    for field in ("question", "answer", "status", "response_ms", "user_name", "feature", "model", "error"):
        assert field in row
    assert row["user_name"] == "דנה"
    assert row["feature"] == "clinic_chat"
    assert isinstance(row["response_ms"], int) and row["response_ms"] >= 0
    body = res.json()
    assert body["id"] is not None
    assert set(body) == {"id", "question", "answer", "status", "response_ms"}


def test_identifiers_are_masked_in_log_and_response(client, monkeypatch):
    fake = FakeSupabase()
    use_fake_db(monkeypatch, fake)

    res = client.post("/ai-requests", json={"question": "אני 123456782, טלפון 050-1234567"})

    row = fake.data["ai_requests"][0]
    assert "123456782" not in row["question"]
    assert "050-1234567" not in row["question"]
    assert row["question"].count("***") == 2
    assert "123456782" not in res.json()["question"]


def test_anonymous_user_is_logged_as_guest(client, monkeypatch):
    fake = FakeSupabase()
    use_fake_db(monkeypatch, fake)
    client.post("/ai-requests", json={"question": "שאלה"})
    assert fake.data["ai_requests"][0]["user_name"] == "אורח"


def test_log_failure_does_not_break_request(client, monkeypatch):
    use_fake_db(monkeypatch, FakeSupabase(error=RuntimeError("db down")))
    res = client.post("/ai-requests", json={"question": "שאלה"})
    assert res.status_code == 201
    assert res.json()["id"] is None


def test_log_masks_answer_and_error():
    fake = FakeSupabase()
    log_ai_request(
        fake,
        question="q",
        answer="נחזור אליך ל-052-1112233",
        status="error",
        response_ms=5,
        error="failed for a@b.com",
    )
    row = fake.data["ai_requests"][0]
    assert row["answer"] == "נחזור אליך ל-***"
    assert row["error"] == "failed for ***"


def test_empty_question_is_rejected(client, monkeypatch):
    use_fake_db(monkeypatch, FakeSupabase())
    assert client.post("/ai-requests", json={"question": "   "}).status_code == 422


def test_list_returns_latest_rows(client, monkeypatch):
    fake = FakeSupabase({"ai_requests": [{"id": 1, "question": "a"}]})
    use_fake_db(monkeypatch, fake)
    res = client.get("/ai-requests?limit=5")
    assert res.status_code == 200
    assert res.json() == [{"id": 1, "question": "a"}]
    assert fake.calls[0]["order"] == ("created_at", True)
    assert fake.calls[0]["limit"] == 5


def test_chat_still_answers_when_database_is_not_configured(client, monkeypatch):
    from fastapi import HTTPException

    def no_db():
        raise HTTPException(status_code=503, detail="Database is not configured")

    monkeypatch.setattr("routers.ai_requests.get_supabase", no_db)
    res = client.post("/ai-requests", json={"question": "שאלה"})
    assert res.status_code == 201
    assert res.json()["id"] is None
