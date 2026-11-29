from tests.conftest import FakeSupabase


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
            ]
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
    fake = FakeSupabase({"appointments": []})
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
    fake = FakeSupabase({"appointments": []})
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