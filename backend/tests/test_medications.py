"""Tests for Story #22 "View medication stock" (Task 256).

Uses the team's FakeSupabase helper (tests/conftest.py), so the real database is never touched.
The shared helper has no .ilike(), so this file adds it in a small subclass.
"""
from tests.conftest import FakeQuery, FakeResult, FakeSupabase

SAMPLE_ROWS = [
    {"id": 1, "name": "אקמול", "dosage": "500mg", "stock_quantity": 150, "min_stock": 50,
     "batch_number": "B-1001", "expiry_date": "2027-06-30"},
    {"id": 2, "name": "אופטלגין", "dosage": "500mg", "stock_quantity": 20, "min_stock": 30,
     "batch_number": "B-1002", "expiry_date": "2027-01-31"},
    {"id": 3, "name": "Moxypen", "dosage": "250mg", "stock_quantity": 80, "min_stock": 40,
     "batch_number": "B-1003", "expiry_date": "2026-12-15"},
]


class StockQuery(FakeQuery):
    """FakeQuery + case-insensitive ilike('%text%') on one column."""

    def ilike(self, column, pattern):
        self.call["filters"].append(("ilike", column, pattern))
        return self

    def execute(self):
        result = super().execute().data
        for op, column, value in self.call["filters"]:
            if op == "ilike":
                needle = value.strip("%").lower()
                result = [r for r in result if needle in str(r.get(column, "")).lower()]
        return FakeResult(result)


class StockFake(FakeSupabase):
    def table(self, name):
        return StockQuery(self, name)


def use_fake(monkeypatch, rows=SAMPLE_ROWS):
    fake = StockFake({"medications": rows})
    monkeypatch.setattr("routers.medications.get_supabase", lambda: fake)
    return fake


def test_list_returns_required_fields(client, monkeypatch):
    fake = use_fake(monkeypatch)
    res = client.get("/medications")
    assert res.status_code == 200
    assert len(res.json()) == 3
    columns = fake.calls[0]["columns"]
    for field in ("name", "stock_quantity", "batch_number", "expiry_date"):
        assert field in columns
    assert "*" not in columns  # only the needed columns (PERFORMANCE)


def test_search_filters_by_name_case_insensitive(client, monkeypatch):
    use_fake(monkeypatch)
    res = client.get("/medications", params={"search": "moxy"})
    assert res.status_code == 200
    assert [m["name"] for m in res.json()] == ["Moxypen"]


def test_search_in_hebrew(client, monkeypatch):
    use_fake(monkeypatch)
    res = client.get("/medications", params={"search": "אקמ"})
    assert [m["name"] for m in res.json()] == ["אקמול"]


def test_search_with_no_match_returns_empty_list(client, monkeypatch):
    use_fake(monkeypatch)
    res = client.get("/medications", params={"search": "לא קיים"})
    assert res.status_code == 200
    assert res.json() == []


def test_database_error_returns_500(client, monkeypatch):
    fake = StockFake({"medications": SAMPLE_ROWS}, error=RuntimeError("db down"))
    monkeypatch.setattr("routers.medications.get_supabase", lambda: fake)
    res = client.get("/medications")
    assert res.status_code == 500
