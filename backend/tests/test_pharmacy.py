"""Tests for Story #20 "View patient's active prescriptions" (Task 244).

Uses the team's FakeSupabase helper (tests/conftest.py); the real database is never touched.
"""
from tests.conftest import FakeSupabase

PATIENTS = [
    {"id": 1, "full_name": "יעקב לוי", "id_number": "012345678"},
    {"id": 2, "full_name": "שרה כהן", "id_number": "987654321"},
]


def rx(id, status="Active", expiration="2099-12-31", quantity=2, stock=10, patient_id=1):
    return {
        "id": id, "created_at": "2026-11-25T10:00:00+00:00", "patient_id": patient_id,
        "medication_id": 1, "dosage": "500mg", "quantity": quantity, "doctor_name": 'ד"ר רפאל',
        "expiration_date": expiration, "status": status, "dispensed_at": None, "dispensed_by": None,
        "medications": {"name": "אקמול", "stock_quantity": stock},
    }


def use_fake(monkeypatch, prescriptions):
    fake = FakeSupabase({"patients": PATIENTS, "prescriptions": prescriptions})
    monkeypatch.setattr("routers.pharmacy.get_supabase", lambda: fake)
    return fake


def test_returns_only_active_prescriptions(client, monkeypatch):
    use_fake(monkeypatch, [rx(1), rx(2, status="Dispensed")])
    res = client.get("/pharmacy/prescriptions", params={"id_number": "012345678"})
    assert res.status_code == 200
    body = res.json()
    assert body["patient"]["full_name"] == "יעקב לוי"
    assert [p["id"] for p in body["prescriptions"]] == [1]
    p = body["prescriptions"][0]
    for field in ("medication_name", "dosage", "quantity", "doctor_name", "issue_date", "in_stock"):
        assert field in p


def test_expired_prescription_is_excluded(client, monkeypatch):
    use_fake(monkeypatch, [rx(1), rx(2, expiration="2020-01-01")])
    res = client.get("/pharmacy/prescriptions", params={"id_number": "012345678"})
    assert [p["id"] for p in res.json()["prescriptions"]] == [1]


def test_in_stock_flag(client, monkeypatch):
    use_fake(monkeypatch, [rx(1, quantity=2, stock=10), rx(2, quantity=5, stock=3)])
    res = client.get("/pharmacy/prescriptions", params={"id_number": "012345678"})
    flags = {p["id"]: p["in_stock"] for p in res.json()["prescriptions"]}
    assert flags == {1: True, 2: False}


def test_patient_not_found_returns_404(client, monkeypatch):
    use_fake(monkeypatch, [rx(1)])
    res = client.get("/pharmacy/prescriptions", params={"id_number": "000000000"})
    assert res.status_code == 404
    assert "לא נמצא" in res.json()["detail"]


def test_patient_without_prescriptions_returns_empty_list(client, monkeypatch):
    use_fake(monkeypatch, [rx(1, patient_id=1)])
    res = client.get("/pharmacy/prescriptions", params={"id_number": "987654321"})
    assert res.status_code == 200
    assert res.json()["prescriptions"] == []


def test_status_filter_dispensed_and_all(client, monkeypatch):
    use_fake(monkeypatch, [rx(1), rx(2, status="Dispensed")])
    dispensed = client.get("/pharmacy/prescriptions", params={"id_number": "012345678", "status": "Dispensed"})
    assert [p["id"] for p in dispensed.json()["prescriptions"]] == [2]
    every = client.get("/pharmacy/prescriptions", params={"id_number": "012345678", "status": "All"})
    assert sorted(p["id"] for p in every.json()["prescriptions"]) == [1, 2]


def test_invalid_status_returns_400(client, monkeypatch):
    use_fake(monkeypatch, [])
    res = client.get("/pharmacy/prescriptions", params={"id_number": "012345678", "status": "Bad"})
    assert res.status_code == 400
