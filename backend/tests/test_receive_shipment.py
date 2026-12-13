"""Tests for Story #23 "Receive a shipment" (Task 259).

Uses the team's FakeSupabase helper (tests/conftest.py); the real database is never touched.
"""
from datetime import date

import pytest

from routers import medications
from tests.conftest import FakeSupabase

TODAY = date(2026, 12, 13)
VALID = {"quantity": 30, "batch_number": "B-2001", "expiry_date": "2027-12-31"}


@pytest.fixture
def stock(monkeypatch):
    """One medication below its minimum (5 < 20), like 'אופטלגין' in the sample data."""
    fake = FakeSupabase({"medications": [
        {"id": 1, "name": "אופטלגין", "dosage": "500mg", "stock_quantity": 5, "min_stock": 20,
         "batch_number": "B-1002", "expiry_date": "2027-01-31"},
    ]})
    monkeypatch.setattr("routers.medications.get_supabase", lambda: fake)
    monkeypatch.setattr(medications, "clinic_today", lambda: TODAY)
    return fake


def field_error(res, field):
    """The Hebrew message that the screen shows next to one field."""
    return next(e["msg"] for e in res.json()["detail"] if e["loc"][-1] == field)


def test_valid_shipment_adds_to_stock(client, stock):
    res = client.post("/medications/1/receive", json=VALID)

    assert res.status_code == 200
    body = res.json()
    assert body["stock_quantity"] == 35  # 5 + 30
    assert body["batch_number"] == "B-2001"
    assert body["expiry_date"] == "2027-12-31"
    assert stock.data["medications"][0]["stock_quantity"] == 35  # really saved


def test_shipment_clears_low_stock_alert(client, stock):
    assert [m["name"] for m in client.get("/medications/low-stock").json()] == ["אופטלגין"]

    client.post("/medications/1/receive", json=VALID)

    assert client.get("/medications/low-stock").json() == []  # 35 >= 20


@pytest.mark.parametrize("quantity", [0, -5, 2.5, "abc"])
def test_invalid_quantity_returns_422_with_message(client, stock, quantity):
    res = client.post("/medications/1/receive", json={**VALID, "quantity": quantity})

    assert res.status_code == 422
    assert "מספר שלם וחיובי" in field_error(res, "quantity")
    assert stock.calls == []  # nothing was read or saved


def test_past_expiry_date_returns_422(client, stock):
    res = client.post("/medications/1/receive", json={**VALID, "expiry_date": "2026-12-12"})

    assert res.status_code == 422
    assert "כבר עבר" in field_error(res, "expiry_date")


def test_empty_batch_returns_422(client, stock):
    res = client.post("/medications/1/receive", json={**VALID, "batch_number": "  "})

    assert res.status_code == 422
    assert "אצווה" in field_error(res, "batch_number")


def test_unknown_medication_returns_404(client, stock):
    res = client.post("/medications/999/receive", json=VALID)

    assert res.status_code == 404
    assert "לא נמצאה" in res.json()["detail"]
