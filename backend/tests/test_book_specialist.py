"""Story #128: book the recommended specialist in one click (nearest free slots first)."""
from datetime import datetime

import pytest

from routers import appointments
from tests.conftest import FakeSupabase

DOCTOR = 'ד"ר כהן'
# Wednesday 09/12/2026, 10:30 Israel time
NOW = datetime(2026, 12, 9, 10, 30, tzinfo=appointments.CLINIC_TZ)


@pytest.fixture
def frozen_clock(monkeypatch):
    monkeypatch.setattr(appointments, "_now_in_clinic", lambda: NOW)


def _use_db(monkeypatch, rows):
    monkeypatch.setattr("routers.appointments.get_supabase", lambda: FakeSupabase({"appointments": rows}))


def _row(time, doctor=DOCTOR, status="scheduled"):
    return {"doctor_name": doctor, "appointment_time": time, "status": status}


def test_slots_start_after_now_and_are_sorted(client, monkeypatch, frozen_clock):
    _use_db(monkeypatch, [])

    res = client.get("/appointments/next-free", params={"doctor_name": DOCTOR, "limit": 3})

    assert res.status_code == 200
    assert res.json()["slots"] == [
        {"date": "2026-12-09", "time": "11:00"},
        {"date": "2026-12-09", "time": "12:00"},
        {"date": "2026-12-09", "time": "13:00"},
    ]


def test_booked_slots_are_skipped_but_cancelled_are_free(client, monkeypatch, frozen_clock):
    _use_db(
        monkeypatch,
        [
            _row("2026-12-09 11:00:00+02"),
            _row("2026-12-09T10:00:00+00:00"),  # 12:00 Israel time, as Supabase returns it
            _row("2026-12-09 13:00:00+02", status="cancelled"),
            _row("2026-12-09 14:00:00+02", doctor='ד"ר לוי'),  # another doctor
        ],
    )

    res = client.get("/appointments/next-free", params={"doctor_name": DOCTOR, "limit": 2})

    assert [s["time"] for s in res.json()["slots"]] == ["13:00", "14:00"]


def test_full_day_moves_to_next_day_and_skips_saturday(client, monkeypatch):
    friday_evening = datetime(2026, 12, 11, 17, 0, tzinfo=appointments.CLINIC_TZ)
    monkeypatch.setattr(appointments, "_now_in_clinic", lambda: friday_evening)
    _use_db(monkeypatch, [])

    res = client.get("/appointments/next-free", params={"doctor_name": DOCTOR, "limit": 1})

    assert res.json()["slots"] == [{"date": "2026-12-13", "time": "09:00"}]  # Sunday


def test_database_error_returns_500(client, monkeypatch, frozen_clock):
    def broken():
        raise RuntimeError("db down")

    monkeypatch.setattr("routers.appointments.get_supabase", broken)

    res = client.get("/appointments/next-free", params={"doctor_name": DOCTOR})

    assert res.status_code == 500


def test_doctor_name_is_required(client):
    assert client.get("/appointments/next-free").status_code == 422
