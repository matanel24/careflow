"""Tests for Story #66 "View patient medical history" (Task #74).

Uses the team's FakeSupabase helper (tests/conftest.py); the real database is never touched.
"""
from tests.conftest import FakeSupabase

PATIENTS = [
    {
        "id": 1,
        "full_name": "יעקב לוי",
        "id_number": "012345678",
        "phone": "050-1234567",
        "birth_date": "1980-05-15",
    },
    {
        "id": 3,
        "full_name": "מיכל ישראלי",
        "id_number": "112233445",
        "phone": "052-1112233",
        "birth_date": "2000-01-01",
    },
]

ALLERGIES = [
    {"id": 1, "patient_id": 1, "allergen": "אבקנים", "severity": "mild"},
    {"id": 2, "patient_id": 1, "allergen": "פניצילין", "severity": "critical"},
]

CONDITIONS = [
    {"id": 1, "patient_id": 1, "condition_name": "אסתמה קלה", "since": "2018-09-01"},
    {"id": 2, "patient_id": 1, "condition_name": "יתר לחץ דם", "since": "2021-04-12"},
]

DIAGNOSES = [
    {"id": 1, "patient_id": 1, "diagnosis": "דלקת ריאות קלה", "diagnosed_at": "2024-03-10", "doctor_name": 'ד"ר רפאל'},
    {"id": 2, "patient_id": 1, "diagnosis": "דלקת גרון חיידקית", "diagnosed_at": "2025-11-05", "doctor_name": 'ד"ר רפאל'},
]


def use_fake(monkeypatch, error=None):
    fake = FakeSupabase(
        {
            "patients": PATIENTS,
            "patient_allergies": ALLERGIES,
            "patient_conditions": CONDITIONS,
            "diagnoses": DIAGNOSES,
        },
        error=error,
    )
    monkeypatch.setattr("routers.patients.get_supabase", lambda: fake)
    return fake


def test_get_patient_history_returns_all_sections_sorted(client, monkeypatch):
    fake = use_fake(monkeypatch)
    res = client.get("/patients/1/history")
    assert res.status_code == 200

    body = res.json()
    assert body["patient"]["id"] == 1
    assert body["patient"]["full_name"] == "יעקב לוי"
    # Critical allergies come first
    assert [a["severity"] for a in body["allergies"]] == ["critical", "mild"]
    assert body["allergies"][0]["allergen"] == "פניצילין"
    # Conditions and diagnoses are sorted newest-first
    assert [c["condition_name"] for c in body["conditions"]] == ["יתר לחץ דם", "אסתמה קלה"]
    assert [d["diagnosis"] for d in body["diagnoses"]] == ["דלקת גרון חיידקית", "דלקת ריאות קלה"]
    assert [call["table"] for call in fake.calls] == [
        "patients",
        "patient_allergies",
        "patient_conditions",
        "diagnoses",
        "visit_summaries",
    ]


def test_get_patient_history_empty_records(client, monkeypatch):
    use_fake(monkeypatch)
    res = client.get("/patients/3/history")
    assert res.status_code == 200
    body = res.json()
    assert body["patient"]["id"] == 3
    assert body["allergies"] == []
    assert body["conditions"] == []
    assert body["diagnoses"] == []


def test_get_patient_history_not_found(client, monkeypatch):
    use_fake(monkeypatch)
    res = client.get("/patients/999/history")
    assert res.status_code == 404


def test_get_patient_history_invalid_id_returns_404(client, monkeypatch):
    fake = use_fake(monkeypatch)
    res = client.get("/patients/0/history")
    assert res.status_code == 404
    assert fake.calls == []


def test_get_patient_history_database_error_returns_500(client, monkeypatch):
    use_fake(monkeypatch, error=RuntimeError("db down"))
    res = client.get("/patients/1/history")
    assert res.status_code == 500
