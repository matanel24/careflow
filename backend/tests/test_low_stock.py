"""Tests for Story #24 "Low stock alert" (Task 272).

Uses the team's FakeSupabase helper (tests/conftest.py); the real database is never touched.
"""
from tests.conftest import FakeResult, FakeSupabase


def med(id, name, stock, minimum):
    return {"id": id, "name": name, "stock_quantity": stock, "min_stock": minimum}


def use_fake(monkeypatch, fake):
    monkeypatch.setattr("routers.medications.get_supabase", lambda: fake)
    monkeypatch.setattr("routers.pharmacy.get_supabase", lambda: fake)
    return fake


def low_stock_names(client):
    res = client.get("/medications/low-stock")
    assert res.status_code == 200
    return [m["name"] for m in res.json()]


def test_below_minimum_is_listed(client, monkeypatch):
    use_fake(monkeypatch, FakeSupabase({"medications": [med(1, "אופטלגין", 5, 20)]}))
    assert low_stock_names(client) == ["אופטלגין"]


def test_at_or_above_minimum_is_not_listed(client, monkeypatch):
    rows = [med(1, "אקמול", 150, 50), med(2, "נורופן", 30, 30)]
    use_fake(monkeypatch, FakeSupabase({"medications": rows}))
    assert low_stock_names(client) == []


class DispensingFake(FakeSupabase):
    """Like the real SQL function: dispensing lowers medications.stock_quantity."""

    def rpc(self, name, params=None):
        self.calls.append({"rpc": name, "params": params})
        rx = next(r for r in self.data["prescriptions"] if r["id"] == params["p_prescription_id"])
        medication = next(m for m in self.data["medications"] if m["id"] == rx["medication_id"])
        medication["stock_quantity"] -= rx["quantity"]
        rx["status"] = "Dispensed"
        result = FakeResult({"prescription_id": rx["id"], "stock_quantity": medication["stock_quantity"]})
        return type("Rpc", (), {"execute": lambda self: result})()


def test_dispense_that_crosses_minimum_creates_alert(client, monkeypatch):
    fake = DispensingFake({
        "medications": [med(1, "אקמול", 25, 20)],
        "prescriptions": [{"id": 7, "medication_id": 1, "quantity": 10, "status": "Active"}],
    })
    use_fake(monkeypatch, fake)
    assert low_stock_names(client) == []  # 25 >= 20: no alert yet

    res = client.post("/pharmacy/prescriptions/7/dispense", json={"pharmacist_name": "אביתר"})
    assert res.status_code == 200
    assert res.json()["stock_quantity"] == 15

    assert low_stock_names(client) == ["אקמול"]  # 15 < 20: alert


def test_database_error_returns_500(client, monkeypatch):
    use_fake(monkeypatch, FakeSupabase({"medications": []}, error=RuntimeError("db down")))
    res = client.get("/medications/low-stock")
    assert res.status_code == 500
