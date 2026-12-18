from datetime import datetime
from zoneinfo import ZoneInfo

from tests.conftest import FakeSupabase

CLINIC_TZ = ZoneInfo("Asia/Jerusalem")


def test_list_appointments(client, monkeypatch):
    fake = FakeSupabase(
        {
            "appointments": [
                {
                    "id": 1,
                    "patient_name": "יעקב לוי",
                    "doctor_name": 'ד"ר רפאל',
                    "specialty": "רפואת משפחה",
                    "appointment_time": "2026-11-25 10:00:00+02",
                    "status": "scheduled",
                }
            ]
        }
    )
    monkeypatch.setattr("routers.appointments.get_supabase", lambda: fake)

    res = client.get("/appointments")
    assert res.status_code == 200
    assert len(res.json()) == 1
    assert res.json()[0]["doctor_name"] == 'ד"ר רפאל'


def test_doctor_schedule_shows_only_available_slots(client, monkeypatch):
    fake = FakeSupabase(
        {
            "appointments": [
                {
                    "id": 1,
                    "patient_name": "יעקב לוי",
                    "doctor_name": 'ד"ר רפאל',
                    "specialty": "רפואת משפחה",
                    "appointment_time": "2026-11-25 10:00:00+02",
                    "status": "scheduled",
                },
                {
                    "id": 2,
                    "patient_name": "דוד מזרחי",
                    "doctor_name": 'ד"ר רפאל',
                    "specialty": "רפואת משפחה",
                    "appointment_time": "2026-11-25 11:00:00+02",
                    "status": "cancelled",
                },
                {
                    "id": 3,
                    "patient_name": "שרה כהן",
                    "doctor_name": 'ד"ר כהן',
                    "specialty": "אורטופדיה",
                    "appointment_time": "2026-11-25 14:00:00+02",
                    "status": "scheduled",
                },
            ],
            "doctor_blocked_slots": [],
        }
    )
    monkeypatch.setattr("routers.appointments.get_supabase", lambda: fake)

    res = client.get(
        "/appointments/schedule",
        params={"doctor_name": 'ד"ר רפאל', "date": "2026-11-25"},
    )
    assert res.status_code == 200
    body = res.json()
    assert "10:00" not in body["available_slots"]
    assert "10:00" in body["booked_slots"]
    assert "11:00" in body["available_slots"]
    assert "14:00" in body["available_slots"]


def test_book_appointment_success(client, monkeypatch):
    fake = FakeSupabase({"appointments": [], "doctor_blocked_slots": []})
    monkeypatch.setattr("routers.appointments.get_supabase", lambda: fake)

    payload = {
        "patient_name": "אורי פינטו",
        "doctor_name": 'ד"ר רפאל',
        "specialty": "רפואת משפחה",
        "appointment_time": "2026-11-25 12:00:00+02",
    }
    res = client.post("/appointments", json=payload)
    assert res.status_code == 201
    body = res.json()
    assert body["patient_name"] == "אורי פינטו"
    assert body["status"] == "scheduled"


def test_cannot_double_book_same_slot(client, monkeypatch):
    fake = FakeSupabase({"appointments": [], "doctor_blocked_slots": []})
    monkeypatch.setattr("routers.appointments.get_supabase", lambda: fake)

    payload = {
        "patient_name": "אורי פינטו",
        "doctor_name": 'ד"ר רפאל',
        "specialty": "רפואת משפחה",
        "appointment_time": "2026-11-25 12:00:00+02",
    }
    first = client.post("/appointments", json=payload)
    assert first.status_code == 201

    second = client.post(
        "/appointments",
        json={**payload, "patient_name": "מטופל אחר"},
    )
    assert second.status_code == 409


# Supabase returns timestamptz in UTC: an appointment booked for 10:00+02 comes back as 08:00+00:00
SUPABASE_ROW = {
    "id": 1,
    "patient_name": "יעקב לוי",
    "doctor_name": 'ד"ר רפאל',
    "specialty": "רפואת משפחה",
    "appointment_time": "2026-11-25T08:00:00+00:00",
    "status": "scheduled",
}


def test_schedule_uses_israel_time_from_supabase_utc(client, monkeypatch):
    fake = FakeSupabase({"appointments": [dict(SUPABASE_ROW)], "doctor_blocked_slots": []})
    monkeypatch.setattr("routers.appointments.get_supabase", lambda: fake)
    body = client.get(
        "/appointments/schedule", params={"doctor_name": 'ד"ר רפאל', "date": "2026-11-25"}
    ).json()
    assert body["booked_slots"] == ["10:00"]
    assert "10:00" not in body["available_slots"]


def test_cannot_double_book_when_supabase_returns_utc(client, monkeypatch):
    fake = FakeSupabase({"appointments": [dict(SUPABASE_ROW)], "doctor_blocked_slots": []})
    monkeypatch.setattr("routers.appointments.get_supabase", lambda: fake)
    res = client.post(
        "/appointments",
        json={
            "patient_name": "מטופל אחר",
            "doctor_name": 'ד"ר רפאל',
            "specialty": "רפואת משפחה",
            "appointment_time": "2026-11-25 10:00:00+02",
        },
    )
    assert res.status_code == 409


def test_invalid_time_returns_400(client, monkeypatch):
    monkeypatch.setattr("routers.appointments.get_supabase", lambda: FakeSupabase())
    res = client.post(
        "/appointments",
        json={"patient_name": "א", "doctor_name": "ב", "specialty": "ג", "appointment_time": "מחר"},
    )
    assert res.status_code == 400


def test_cancel_appointment_releases_slot_for_rebooking(client, monkeypatch):
    fake = FakeSupabase({"appointments": [dict(SUPABASE_ROW)], "doctor_blocked_slots": []})
    monkeypatch.setattr("routers.appointments.get_supabase", lambda: fake)
    monkeypatch.setattr(
        "routers.appointments._now_in_clinic",
        lambda: datetime(2026, 11, 20, 9, 0, tzinfo=CLINIC_TZ),
    )

    cancel_res = client.patch("/appointments/1/cancel")
    assert cancel_res.status_code == 200
    cancelled = cancel_res.json()
    assert cancelled["status"] == "cancelled"
    assert cancelled["cancelled_at"] is not None

    schedule_res = client.get(
        "/appointments/schedule",
        params={"doctor_name": 'ד"ר רפאל', "date": "2026-11-25"},
    )
    assert "10:00" in schedule_res.json()["available_slots"]

    rebook_res = client.post(
        "/appointments",
        json={
            "patient_name": "מטופל חדש",
            "doctor_name": 'ד"ר רפאל',
            "specialty": "רפואת משפחה",
            "appointment_time": "2026-11-25 10:00:00+02",
        },
    )
    assert rebook_res.status_code == 201


def test_cancel_nonexistent_appointment_returns_404(client, monkeypatch):
    fake = FakeSupabase({"appointments": []})
    monkeypatch.setattr("routers.appointments.get_supabase", lambda: fake)

    res = client.patch("/appointments/999/cancel")
    assert res.status_code == 404


def test_cancel_already_cancelled_or_arrived_returns_409(client, monkeypatch):
    fake = FakeSupabase(
        {
            "appointments": [
                {**SUPABASE_ROW, "id": 10, "status": "cancelled"},
                {**SUPABASE_ROW, "id": 11, "status": "arrived"},
            ]
        }
    )
    monkeypatch.setattr("routers.appointments.get_supabase", lambda: fake)
    monkeypatch.setattr(
        "routers.appointments._now_in_clinic",
        lambda: datetime(2026, 11, 20, 9, 0, tzinfo=CLINIC_TZ),
    )

    assert client.patch("/appointments/10/cancel").status_code == 409
    assert client.patch("/appointments/11/cancel").status_code == 409


def test_cancel_past_appointment_returns_400(client, monkeypatch):
    fake = FakeSupabase({"appointments": [dict(SUPABASE_ROW)]})
    monkeypatch.setattr("routers.appointments.get_supabase", lambda: fake)
    monkeypatch.setattr(
        "routers.appointments._now_in_clinic",
        lambda: datetime(2026, 11, 26, 9, 0, tzinfo=CLINIC_TZ),
    )

    res = client.patch("/appointments/1/cancel")
    assert res.status_code == 400


def test_block_and_unblock_slot_workflow(client, monkeypatch):
    fake = FakeSupabase({"appointments": [], "doctor_blocked_slots": []})
    monkeypatch.setattr("routers.appointments.get_supabase", lambda: fake)

    block_res = client.post(
        "/appointments/block-slot",
        json={
            "doctor_name": 'ד"ר רפאל',
            "date": "2026-11-25",
            "slot_time": "13:00",
            "reason": "ישיבת צוות",
        },
    )
    assert block_res.status_code == 201
    blocked_id = block_res.json()["id"]

    schedule_res = client.get(
        "/appointments/schedule",
        params={"doctor_name": 'ד"ר רפאל', "date": "2026-11-25"},
    )
    assert "13:00" not in schedule_res.json()["available_slots"]
    assert "13:00" in schedule_res.json()["blocked_slots"]

    book_blocked_res = client.post(
        "/appointments",
        json={
            "patient_name": "מטופל חסום",
            "doctor_name": 'ד"ר רפאל',
            "specialty": "רפואת משפחה",
            "appointment_time": "2026-11-25 13:00:00+02",
        },
    )
    assert book_blocked_res.status_code == 409

    unblock_res = client.delete(f"/appointments/blocked-slots/{blocked_id}")
    assert unblock_res.status_code == 200

    schedule_after = client.get(
        "/appointments/schedule",
        params={"doctor_name": 'ד"ר רפאל', "date": "2026-11-25"},
    )
    assert "13:00" in schedule_after.json()["available_slots"]


def test_block_slot_conflicts_and_not_found(client, monkeypatch):
    fake = FakeSupabase(
        {
            "appointments": [dict(SUPABASE_ROW)],
            "doctor_blocked_slots": [
                {
                    "id": 5,
                    "doctor_name": 'ד"ר רפאל',
                    "blocked_date": "2026-11-25",
                    "slot_time": "15:00",
                    "reason": "",
                }
            ],
        }
    )
    monkeypatch.setattr("routers.appointments.get_supabase", lambda: fake)

    # Booked slot (10:00) -> 409
    res_booked = client.post(
        "/appointments/block-slot",
        json={"doctor_name": 'ד"ר רפאל', "date": "2026-11-25", "slot_time": "10:00"},
    )
    assert res_booked.status_code == 409

    # Already blocked slot (15:00) -> 409
    res_dup = client.post(
        "/appointments/block-slot",
        json={"doctor_name": 'ד"ר רפאל', "date": "2026-11-25", "slot_time": "15:00"},
    )
    assert res_dup.status_code == 409

    # Delete non-existent block -> 404
    res_missing = client.delete("/appointments/blocked-slots/999")
    assert res_missing.status_code == 404


def test_check_in_appointment_success_and_conflicts(client, monkeypatch):
    fake = FakeSupabase(
        {
            "appointments": [
                dict(SUPABASE_ROW),
                {**SUPABASE_ROW, "id": 2, "status": "cancelled"},
                {**SUPABASE_ROW, "id": 3, "status": "arrived"},
            ]
        }
    )
    monkeypatch.setattr("routers.appointments.get_supabase", lambda: fake)

    ok_res = client.patch("/appointments/1/check-in")
    assert ok_res.status_code == 200
    assert ok_res.json()["status"] == "arrived"
    assert ok_res.json()["arrived_at"] is not None

    assert client.patch("/appointments/999/check-in").status_code == 404
    assert client.patch("/appointments/2/check-in").status_code == 409
    assert client.patch("/appointments/3/check-in").status_code == 409
