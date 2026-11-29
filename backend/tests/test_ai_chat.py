"""Story #106: the chat answers common clinic questions (AI client mocked, no real API calls)."""
import pytest

from ai import client as ai_client
from tests.conftest import FakeSupabase

COMMON_QUESTIONS = [
    ("מה שעות הפתיחה של המרפאה?", "המרפאה פתוחה בימים א׳-ה׳ 08:00-20:00 וביום ו׳ 08:00-13:00."),
    ("איפה נמצא הסניף בתל אביב?", "הסניף בתל אביב נמצא בדרך בגין 50."),
    ("איך קובעים תור?", "אפשר לקבוע תור באתר או במוקד *5555."),
    ("איך מבטלים תור?", "יש לבטל באתר או במוקד *5555 לפחות 24 שעות מראש."),
    ("כמה שעות צום לפני בדיקת דם?", "צום של 12 שעות, מותר לשתות מים בלבד."),
    ("מתי בית המרקחת פתוח?", "בית המרקחת פתוח א׳-ה׳ 08:00-19:30 וביום ו׳ 08:00-12:30."),
    ("יש אצלכם רופא ילדים?", "כן, יש במרפאות שירות רפואת ילדים."),
    ("מתי מקבלים תוצאות בדיקת דם?", "בדרך כלל תוך 2-3 ימי עבודה באתר CareFlow."),
    ("אפשר לנהוג אחרי בדיקת עיניים?", "לא, אחרי הרחבת אישונים הראייה מטושטשת. מומלץ להגיע עם מלווה."),
    ("מה עושים במקרה חירום?", "יש להתקשר מיד למד״א 101 או לפנות לחדר המיון הקרוב."),
]


@pytest.fixture
def fake_db(monkeypatch):
    fake = FakeSupabase()
    monkeypatch.setattr("routers.ai_requests.get_supabase", lambda: fake)
    return fake


@pytest.mark.parametrize("question, model_answer", COMMON_QUESTIONS)
def test_common_questions_get_an_answer(client, fake_db, monkeypatch, question, model_answer):
    monkeypatch.setattr(ai_client, "ask_model", lambda q, **kw: model_answer)

    res = client.post("/ai-requests", json={"question": question})

    assert res.status_code == 201
    body = res.json()
    assert body["status"] == "ok"
    assert body["answer"] == model_answer
    assert body["response_ms"] < 5000
    assert fake_db.data["ai_requests"][0]["status"] == "ok"


def test_unsure_answer_offers_human_representative(client, fake_db, monkeypatch):
    monkeypatch.setattr(ai_client, "ask_model", lambda q, **kw: "UNSURE")

    res = client.post("/ai-requests", json={"question": "מה מזג האוויר מחר?"})

    body = res.json()
    assert body["status"] == "unsure"
    assert "לא בטוח, אעביר לנציג" in body["answer"]
    assert fake_db.data["ai_requests"][0]["status"] == "unsure"


def test_missing_key_returns_friendly_message(client, fake_db, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    res = client.post("/ai-requests", json={"question": "מה שעות הפתיחה?"})

    assert res.status_code == 201
    body = res.json()
    assert body["status"] == "error"
    assert "העוזר אינו זמין" in body["answer"]
    row = fake_db.data["ai_requests"][0]
    assert row["status"] == "error"
    assert "GEMINI_API_KEY" in row["error"]


def test_model_receives_masked_question(client, fake_db, monkeypatch):
    seen = {}

    def fake_ask(q, **kw):
        seen["q"] = q
        return "תשובה"

    monkeypatch.setattr(ai_client, "ask_model", fake_ask)
    client.post("/ai-requests", json={"question": "הת״ז שלי 123456782 והטלפון 050-1234567"})
    assert "123456782" not in seen["q"] and "050-1234567" not in seen["q"]


def test_system_prompt_uses_only_clinic_info():
    prompt = ai_client.build_system_prompt(ai_client.load_clinic_info())
    assert "UNSURE" in prompt
    assert "*5555" in prompt  # the approved clinic info is inside the prompt
    assert "101" in prompt


class FakeResponse:
    def __init__(self, status_code, data):
        self.status_code = status_code
        self._data = data
        self.text = str(data)

    def json(self):
        return self._data


def test_ask_model_calls_gemini_with_key_from_env(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("AI_MODEL", "")
    captured = {}

    def fake_post(url, headers, json, timeout):
        captured.update(url=url, headers=headers, json=json, timeout=timeout)
        return FakeResponse(200, {"candidates": [{"content": {"parts": [{"text": " שלום "}]}}]})

    monkeypatch.setattr(ai_client.httpx, "post", fake_post)

    assert ai_client.ask_model("שאלה") == "שלום"
    assert ai_client.DEFAULT_MODEL in captured["url"]
    assert captured["headers"]["x-goog-api-key"] == "test-key"
    assert captured["json"]["contents"][0]["parts"][0]["text"] == "שאלה"


def test_ask_model_raises_on_http_error(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "bad-key")
    monkeypatch.setattr(ai_client.httpx, "post", lambda *a, **kw: FakeResponse(403, {"error": "denied"}))
    with pytest.raises(ai_client.AIError):
        ai_client.ask_model("שאלה")
