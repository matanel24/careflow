"""Story #9: symptom-based specialist recommendation (AI model replaced by a fake)."""
import json

import httpx
import pytest

from ai import client as ai_client
from ai.specialist import DEFAULT_SPECIALTY, SPECIALTIES, parse_recommendation
from routers import symptom_check
from tests.conftest import FakeSupabase


@pytest.fixture
def fake_db(monkeypatch):
    fake = FakeSupabase()
    monkeypatch.setattr("routers.symptom_check.get_supabase", lambda: fake)
    return fake


def fake_model(specialty, reason="מתאים לתסמינים שתיארת"):
    def ask(question, **kwargs):
        ask.calls.append({"question": question, **kwargs})
        return json.dumps({"specialty": specialty, "reason": reason}, ensure_ascii=False)

    ask.calls = []
    return ask


# 5 symptom sets -> the specialty a fake (well-behaved) model would choose
CASES = [
    ("כאב בברך כשאני עולה במדרגות", "אורטופדיה"),
    ("כאבי גב תחתון אחרי הרמה של משהו כבד", "אורטופדיה"),
    ("גרד בעיניים ודמעות כבר שבוע", "עיניים"),
    ("ראייה מטושטשת כשאני קורא", "עיניים"),
    ("חום 38 ושיעול כבר יומיים", "רפואת משפחה"),
]


@pytest.mark.parametrize("symptoms,specialty", CASES)
def test_recommends_one_of_the_clinic_specialties(client, fake_db, monkeypatch, symptoms, specialty):
    monkeypatch.setattr(ai_client, "ask_model", fake_model(specialty))

    res = client.post("/ai/symptom-check", json={"symptoms": symptoms})

    assert res.status_code == 200
    body = res.json()
    assert body["red_flag"] is False
    assert body["specialty"] == specialty
    assert body["specialty"] in SPECIALTIES
    assert "אינה אבחנה רפואית" in body["disclaimer"]
    assert fake_db.data["ai_requests"][0]["feature"] == "symptom_check"


def test_model_gets_masked_text_specialty_prompt_and_json_mode(client, fake_db, monkeypatch):
    model = fake_model("אורטופדיה")
    monkeypatch.setattr(ai_client, "ask_model", model)

    client.post("/ai/symptom-check", json={"symptoms": "ת\"ז 123456789, כאב בכתף"})

    call = model.calls[0]
    assert "123456789" not in call["question"]
    assert call["json_output"] is True
    assert all(s in call["system_prompt"] for s in SPECIALTIES)
    assert call["timeout"] == 10


def test_unknown_specialty_from_ai_falls_back_to_family_medicine(client, fake_db, monkeypatch):
    monkeypatch.setattr(ai_client, "ask_model", fake_model("קרדיולוגיה"))

    body = client.post("/ai/symptom-check", json={"symptoms": "דופק מהיר אחרי קפה"}).json()

    assert body["specialty"] == DEFAULT_SPECIALTY
    assert body["status"] == "unsure"
    assert fake_db.data["ai_requests"][0]["status"] == "unsure"


def test_broken_json_falls_back_to_family_medicine():
    result = parse_recommendation("I think you should see an orthopedist")
    assert result == {**result, "specialty": DEFAULT_SPECIALTY, "valid": False}


def test_ai_timeout_returns_fallback_and_is_logged(client, fake_db, monkeypatch):
    def timeout(*args, **kwargs):
        raise httpx.ReadTimeout("too slow")

    monkeypatch.setattr(ai_client, "ask_model", timeout)

    res = client.post("/ai/symptom-check", json={"symptoms": "כאב בברך"})

    assert res.status_code == 200  # the screen shows a message, not an error page
    body = res.json()
    assert body["status"] == "timeout"
    assert body["specialty"] == DEFAULT_SPECIALTY
    assert "לא זמין" in body["reason"]
    assert fake_db.data["ai_requests"][0]["status"] == "timeout"


def test_slow_model_is_cut_off_at_the_deadline(client, fake_db, monkeypatch):
    import time

    monkeypatch.setattr(symptom_check, "AI_TIMEOUT_SECONDS", 0.2)  # 10 s in real life
    monkeypatch.setattr(ai_client, "ask_model", lambda *a, **kw: time.sleep(1) or "{}")

    start = time.perf_counter()
    body = client.post("/ai/symptom-check", json={"symptoms": "כאב בברך"}).json()

    assert time.perf_counter() - start < 0.9
    assert body["status"] == "timeout"
