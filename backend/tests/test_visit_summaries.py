"""Tests for Story #72 "Document clinical visit summary" (Task #337).

Uses the team's FakeSupabase helper (tests/conftest.py); the real database is never touched.
"""
from datetime import date

from tests.conftest import FakeSupabase

PATIENTS = [
    {
        "id": 1,
        "full_name": "יעקב לוי",
        "id_number": "012345678",
        "phone": "050-1234567",
        "birth_date": "1980-05-15",
    }
]

APPOINTMENTS = [
    {
        "id": 10,
        "patient_name": "יעקב לוי",
        "doctor_name": 'ד"ר רפאל',
        "specialty": "רפואת משפחה",
        "appointment_time": "2026-12-13T08:00:00+00:00",
        "status": "scheduled",
    }
]


def use_fake(monkeypatch, initial_summaries=None, error=None):
    fake = FakeSupabase(
        {
            "patients": [dict(p) for p in PATIENTS],
            "appointments": [dict(a) for a in APPOINTMENTS],
            "visit_summaries": list(initial_summaries or []),
            "patient_allergies": [],
            "patient_conditions": [],
            "diagnoses": [],
        },
        error=error,
    )
    monkeypatch.setattr("routers.visit_summaries.get_supabase", lambda: fake)
    monkeypatch.setattr("routers.patients.get_supabase", lambda: fake)
    return fake


def test_create_visit_summary_links_appointment_doctor_and_date(client, monkeypatch):
    fake = use_fake(monkeypatch)
    res = client.post(
        "/visit-summaries",
        json={
            "patient_id": 1,
            "appointment_id": 10,
            "chief_complaint": "כאב גרון וחום",
            "clinical_findings": "אודם בלוע, חום 38.1",
            "diagnosis": "דלקת גרון ויראלית",
            "follow_up_instructions": "מנוחה ושתייה מרובה",
        },
    )
    assert res.status_code == 201
    body = res.json()
    assert body["status"] == "ok"
    summary = body["visit_summary"]
    assert summary["patient_id"] == 1
    assert summary["appointment_id"] == 10
    assert summary["doctor_name"] == 'ד"ר רפאל'
    assert summary["visit_date"] == "2026-12-13"
    assert summary["chief_complaint"] == "כאב גרון וחום"
    assert summary["clinical_findings"] == "אודם בלוע, חום 38.1"
    assert summary["diagnosis"] == "דלקת גרון ויראלית"
    assert summary["follow_up_instructions"] == "מנוחה ושתייה מרובה"
    assert fake.data["appointments"][0]["status"] == "completed"


def test_create_visit_summary_without_appointment_uses_today_and_doctor(client, monkeypatch):
    use_fake(monkeypatch)
    res = client.post(
        "/visit-summaries",
        json={
            "patient_id": 1,
            "doctor_name": 'ד"ר יעל לוי',
            "chief_complaint": "כאב ראש",
            "clinical_findings": "בדיקה נוירולוגית תקינה",
            "diagnosis": "מיגרנה",
            "follow_up_instructions": "",
        },
    )
    assert res.status_code == 201
    summary = res.json()["visit_summary"]
    assert summary["appointment_id"] is None
    assert summary["doctor_name"] == 'ד"ר יעל לוי'
    assert summary["visit_date"] == date.today().isoformat()


def test_create_visit_summary_rejects_blank_required_fields(client, monkeypatch):
    use_fake(monkeypatch)
    res = client.post(
        "/visit-summaries",
        json={
            "patient_id": 1,
            "doctor_name": 'ד"ר יעל לוי',
            "chief_complaint": "   ",
            "clinical_findings": "תקין",
            "diagnosis": "בריא",
        },
    )
    assert res.status_code == 422


def test_create_visit_summary_requires_doctor_when_no_appointment(client, monkeypatch):
    use_fake(monkeypatch)
    res = client.post(
        "/visit-summaries",
        json={
            "patient_id": 1,
            "chief_complaint": "שיעול",
            "clinical_findings": "ריאות נקיות",
            "diagnosis": "הצטננות",
        },
    )
    assert res.status_code == 422


def test_create_visit_summary_returns_404_for_missing_patient_or_appointment(client, monkeypatch):
    use_fake(monkeypatch)
    missing_patient = client.post(
        "/visit-summaries",
        json={
            "patient_id": 999,
            "doctor_name": 'ד"ר יעל לוי',
            "chief_complaint": "שיעול",
            "clinical_findings": "תקין",
            "diagnosis": "הצטננות",
        },
    )
    assert missing_patient.status_code == 404

    missing_apt = client.post(
        "/visit-summaries",
        json={
            "patient_id": 1,
            "appointment_id": 999,
            "chief_complaint": "שיעול",
            "clinical_findings": "תקין",
            "diagnosis": "הצטננות",
        },
    )
    assert missing_apt.status_code == 404


def test_visit_summaries_appear_chronologically_in_medical_history(client, monkeypatch):
    existing = [
        {
            "id": 1,
            "patient_id": 1,
            "appointment_id": None,
            "doctor_name": 'ד"ר כהן',
            "visit_date": "2026-11-01",
            "chief_complaint": "כאב גב",
            "clinical_findings": "רגישות מותנית",
            "diagnosis": "מתיחת שריר",
            "follow_up_instructions": "פיזיותרפיה",
            "created_at": "2026-11-01T10:00:00Z",
        },
        {
            "id": 2,
            "patient_id": 1,
            "appointment_id": 10,
            "doctor_name": 'ד"ר רפאל',
            "visit_date": "2026-12-13",
            "chief_complaint": "חום",
            "clinical_findings": "אודם בלוע",
            "diagnosis": "דלקת גרון",
            "follow_up_instructions": "מנוחה",
            "created_at": "2026-12-13T09:00:00Z",
        },
    ]
    use_fake(monkeypatch, initial_summaries=existing)

    history_res = client.get("/patients/1/history")
    assert history_res.status_code == 200
    summaries = history_res.json()["visit_summaries"]
    assert [s["visit_date"] for s in summaries] == ["2026-12-13", "2026-11-01"]

    list_res = client.get("/visit-summaries?patient_id=1")
    assert list_res.status_code == 200
    assert [s["id"] for s in list_res.json()] == [2, 1]
