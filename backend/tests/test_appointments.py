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
    # תור מבוטל (11:00) ותור של רופא אחר (14:00) צריכים להישאר פנויים
    assert "11:00" in body["available_slots"]
    assert "14:00" in body["available_slots"]