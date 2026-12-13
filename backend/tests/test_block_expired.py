"""Tests for Story #25 "Block expired medications" (Task 275).

The blocking itself happens inside the SQL function dispense_prescription (011_block_expired.sql).
Here FakeSupabase plays the function's answers, and we check:
- the API turns 'MEDICATION_EXPIRED <date>' into HTTP 400 with a Hebrew message and the date,
- a valid medication is still dispensed,
- the expiry rule: the expiry day itself is still valid (same rule as in the SQL),
- the stock list marks expired medications (is_expired), for the red row on the screen.
"""
from datetime import date

import pytest

from routers import medications
from routers.medications import is_expired
from tests.conftest import FakeSupabase

URL = "/pharmacy/prescriptions/1/dispense"
BODY = {"pharmacist_name": "אביתר"}
TODAY = date(2026, 12, 13)


def use_fake(monkeypatch, rpc_result=None, error=None):
    fake = FakeSupabase(rpc_results={"dispense_prescription": rpc_result}, error=error)
    monkeypatch.setattr("routers.pharmacy.get_supabase", lambda: fake)
    return fake


def test_valid_medication_is_dispensed(client, monkeypatch):
    use_fake(monkeypatch, rpc_result={"prescription_id": 1, "stock_quantity": 20})
    res = client.post(URL, json=BODY)
    assert res.status_code == 200
    assert res.json()["stock_quantity"] == 20


def test_expired_medication_returns_400_with_date(client, monkeypatch):
    # What the Supabase client raises after RAISE EXCEPTION 'MEDICATION_EXPIRED %', v_expiry
    use_fake(monkeypatch, error=Exception({"message": "MEDICATION_EXPIRED 2026-10-31", "code": "P0001"}))
    res = client.post(URL, json=BODY)
    assert res.status_code == 400
    detail = res.json()["detail"]
    assert "פגת תוקף" in detail
    assert "31/10/2026" in detail


def test_expired_prescription_still_has_its_own_message(client, monkeypatch):
    use_fake(monkeypatch, error=Exception({"message": "PRESCRIPTION_EXPIRED", "code": "P0001"}))
    res = client.post(URL, json=BODY)
    assert res.status_code == 400
    assert "המרשם" in res.json()["detail"]


@pytest.mark.parametrize(
    "expiry,expected",
    [
        ("2026-12-12", True),   # yesterday: expired
        ("2026-12-13", False),  # today: still valid
        ("2027-01-31", False),  # future
        (None, False),          # no expiry date entered
    ],
)
def test_expiry_rule(expiry, expected):
    assert is_expired(expiry, TODAY) is expected


def test_stock_list_marks_expired_medications(client, monkeypatch):
    rows = [
        {"id": 1, "name": "נורופן", "stock_quantity": 30, "min_stock": 10, "expiry_date": "2026-10-31"},
        {"id": 2, "name": "אקמול", "stock_quantity": 150, "min_stock": 50, "expiry_date": "2026-12-13"},
    ]
    monkeypatch.setattr("routers.medications.get_supabase", lambda: FakeSupabase({"medications": rows}))
    monkeypatch.setattr(medications, "clinic_today", lambda: TODAY)

    res = client.get("/medications")

    assert res.status_code == 200
    flags = {m["name"]: m["is_expired"] for m in res.json()}
    assert flags == {"נורופן": True, "אקמול": False}
