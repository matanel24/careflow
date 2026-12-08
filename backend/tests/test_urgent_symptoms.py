"""Story #133: red-flag symptoms trigger an emergency warning (101) before anything else,
and the AI is never called for them."""
import pytest

from ai import client as ai_client
from ai.red_flags import find_red_flags
from tests.conftest import FakeSupabase

URGENT = [
    "יש לי כאב בחזה שמקרין ליד שמאל",
    "קשה לי לנשום מאז הבוקר",
    "אבא שלי התעלף ועכשיו מבולבל",
    "פתאום יש לו פה עקום ודיבור לא ברור",
    "דימום חזק מהאף שלא נעצר כבר חצי שעה",
]
NOT_URGENT = [
    "כאב בברך כשאני עולה במדרגות",
    "גרד בעיניים ודמעות כבר שבוע",
]


@pytest.fixture
def fake_db(monkeypatch):
    fake = FakeSupabase()
    monkeypatch.setattr("routers.symptom_check.get_supabase", lambda: fake)
    return fake


@pytest.fixture
def ai_must_not_be_called(monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("the AI must not be called for urgent symptoms")

    monkeypatch.setattr(ai_client, "ask_model", fail)


@pytest.mark.parametrize("text", URGENT)
def test_urgent_text_returns_101_warning(client, fake_db, ai_must_not_be_called, text):
    res = client.post("/ai/symptom-check", json={"symptoms": text})

    assert res.status_code == 200
    body = res.json()
    assert body["red_flag"] is True
    assert "101" in body["warning"]
    assert body["specialty"] is None  # no booking suggestion before the warning
    assert body["matched"]


@pytest.mark.parametrize("text", NOT_URGENT)
def test_non_urgent_text_has_no_warning(text):
    assert find_red_flags(text) == []


def test_matching_ignores_punctuation_and_extra_spaces():
    assert find_red_flags("כאב   בחזה!!!") == ["כאב או לחץ בחזה"]


def test_urgent_request_is_logged_with_masked_id(client, fake_db, ai_must_not_be_called):
    client.post("/ai/symptom-check", json={"symptoms": "ת\"ז 123456789, יש לי קוצר נשימה"})

    row = fake_db.data["ai_requests"][0]
    assert row["feature"] == "urgent_symptoms"
    assert "123456789" not in row["question"]
    assert "101" in row["answer"]


def test_empty_symptoms_rejected(client, fake_db):
    assert client.post("/ai/symptom-check", json={"symptoms": "   "}).status_code == 422


@pytest.mark.parametrize(
    "text, flag",
    [
        ("כאב חזק בחזה", "כאב או לחץ בחזה"),
        ("יש לי חום וקשה לנשום", "קושי לנשום"),
        ("אמא שלי אומרת שהתעלפתי", "איבוד הכרה או עילפון"),
    ],
)
def test_matching_handles_hebrew_prefix_letters_and_strong_pain(text, flag):
    assert flag in find_red_flags(text)
