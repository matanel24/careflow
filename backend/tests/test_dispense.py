"""Tests for Story #21 "Dispense a prescription" (Task 246).

The real logic (checks + updates in one transaction) is in the SQL function
dispense_prescription (database/migrations/005_dispensing.sql). Here we fake its answers
with FakeSupabase and check that the API maps them to the right HTTP status and Hebrew message.
"""
from tests.conftest import FakeSupabase

URL = "/pharmacy/prescriptions/1/dispense"
BODY = {"pharmacist_name": "אביתר"}


def use_fake(monkeypatch, rpc_result=None, error=None):
    fake = FakeSupabase(rpc_results={"dispense_prescription": rpc_result}, error=error)
    monkeypatch.setattr("routers.pharmacy.get_supabase", lambda: fake)
    return fake


def sql_error(code):
    """What the Supabase client raises when the SQL function does RAISE EXCEPTION '<code>'."""
    return Exception({"message": code, "code": "P0001"})


def test_dispense_success(client, monkeypatch):
    answer = {"prescription_id": 1, "medication_id": 3, "quantity": 14, "stock_quantity": 36}
    fake = use_fake(monkeypatch, rpc_result=answer)
    res = client.post(URL, json=BODY)
    assert res.status_code == 200
    assert res.json()["stock_quantity"] == 36
    assert fake.calls[0] == {
        "rpc": "dispense_prescription",
        "params": {"p_prescription_id": 1, "p_pharmacist": "אביתר"},
    }


def test_double_dispense_returns_409(client, monkeypatch):
    use_fake(monkeypatch, error=sql_error("ALREADY_DISPENSED"))
    res = client.post(URL, json=BODY)
    assert res.status_code == 409
    assert "כבר נופק" in res.json()["detail"]


def test_not_enough_stock_returns_409(client, monkeypatch):
    use_fake(monkeypatch, error=sql_error("NOT_ENOUGH_STOCK"))
    res = client.post(URL, json=BODY)
    assert res.status_code == 409
    assert "מלאי" in res.json()["detail"]


def test_unknown_prescription_returns_404(client, monkeypatch):
    use_fake(monkeypatch, error=sql_error("PRESCRIPTION_NOT_FOUND"))
    res = client.post("/pharmacy/prescriptions/999/dispense", json=BODY)
    assert res.status_code == 404


def test_expired_prescription_returns_400(client, monkeypatch):
    use_fake(monkeypatch, error=sql_error("PRESCRIPTION_EXPIRED"))
    res = client.post(URL, json=BODY)
    assert res.status_code == 400
    assert "פג" in res.json()["detail"]


def test_missing_pharmacist_returns_400(client, monkeypatch):
    fake = use_fake(monkeypatch, rpc_result={})
    res = client.post(URL, json={"pharmacist_name": "  "})
    assert res.status_code == 400
    assert fake.calls == []  # the database is not called at all
