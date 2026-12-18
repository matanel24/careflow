"""Shared test helpers for the whole team.

Tests must never touch the real Supabase database. Use the FakeSupabase helper:

    from tests.conftest import FakeSupabase

    def test_list_medications(client, monkeypatch):
        fake = FakeSupabase({"medications": [{"id": 1, "name": "אקמול"}]})
        monkeypatch.setattr("routers.medications.get_supabase", lambda: fake)
        res = client.get("/medications")
        assert res.status_code == 200
        assert fake.calls[0]["table"] == "medications"

Run all tests:  docker compose run --rm backend pytest
"""
import os
import sys

import pytest
from fastapi.testclient import TestClient

# Make "import main", "from routers import ..." work when pytest runs from backend/
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class FakeQuery:
    """Records one chained query: .table().select().eq().order().limit().execute()."""

    def __init__(self, db, table):
        self.db = db
        self.call = {"table": table, "action": "select", "payload": None, "filters": []}
        db.calls.append(self.call)

    def select(self, *args, **kwargs):
        self.call["action"] = "select"
        self.call["columns"] = args[0] if args else "*"
        return self

    def insert(self, payload, *args, **kwargs):
        self.call["action"] = "insert"
        self.call["payload"] = payload
        return self

    def update(self, payload, *args, **kwargs):
        self.call["action"] = "update"
        self.call["payload"] = payload
        return self

    def delete(self, *args, **kwargs):
        self.call["action"] = "delete"
        return self

    def eq(self, column, value):
        self.call["filters"].append(("eq", column, value))
        return self

    def neq(self, column, value):
        self.call["filters"].append(("neq", column, value))
        return self

    def order(self, column, desc=False, **kwargs):
        self.call["order"] = (column, desc)
        return self

    def limit(self, n, **kwargs):
        self.call["limit"] = n
        return self

    def execute(self):
        if self.db.error:
            raise self.db.error
        rows = self.db.data.get(self.call["table"], [])
        if self.call["action"] == "insert":
            payload = self.call["payload"]
            new_rows = payload if isinstance(payload, list) else [payload]
            saved = []
            for row in new_rows:
                self.db.next_id += 1
                saved.append({"id": self.db.next_id, **row})
            rows.extend(saved)
            self.db.data[self.call["table"]] = rows
            return FakeResult(saved)
        result = rows
        for op, column, value in self.call["filters"]:
            if op == "eq":
                result = [r for r in result if r.get(column) == value]
            elif op == "neq":
                result = [r for r in result if r.get(column) != value]
        if self.call["action"] == "update":
            for r in result:
                r.update(self.call["payload"])
        elif self.call["action"] == "delete":
            to_delete = {id(r) for r in result}
            self.db.data[self.call["table"]] = [r for r in rows if id(r) not in to_delete]
        return FakeResult(list(result))


class FakeRpc:
    def __init__(self, db, name, params):
        self.db = db
        db.calls.append({"rpc": name, "params": params})
        self.name = name

    def execute(self):
        if self.db.error:
            raise self.db.error
        return FakeResult(self.db.rpc_results.get(self.name, []))


class FakeResult:
    def __init__(self, data):
        self.data = data


class FakeSupabase:
    """Small in-memory stand-in for the Supabase client.

    data:        {"table_name": [rows...]} returned by select / updated by update
    rpc_results: {"function_name": data} returned by .rpc(name, params).execute()
    error:       an Exception to raise from every execute() (to test error handling)
    calls:       list of every query made, so tests can check what the router did
    """

    def __init__(self, data=None, rpc_results=None, error=None):
        self.data = {k: list(v) for k, v in (data or {}).items()}
        self.rpc_results = rpc_results or {}
        self.error = error
        self.calls = []
        self.next_id = 100

    def table(self, name):
        return FakeQuery(self, name)

    def rpc(self, name, params=None):
        return FakeRpc(self, name, params or {})


@pytest.fixture
def client():
    """FastAPI TestClient for the whole app."""
    from main import app

    return TestClient(app)


@pytest.fixture
def fake_db():
    """An empty FakeSupabase; fill fake_db.data in the test if needed."""
    return FakeSupabase()
