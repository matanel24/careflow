from datetime import date, timedelta
from types import SimpleNamespace
from fastapi.testclient import TestClient
from main import app
import routers.prescriptions as prescriptions_router

client = TestClient(app)


class FakeQuery:
    def __init__(self, table_name: str):
        self.table_name = table_name
        self.filter_id = None
        self.inserted_payload = None

    def select(self, *_args, **_kwargs):
        return self

    def eq(self, column: str, value):
        if column == "id":
            self.filter_id = value
        return self

    def insert(self, payload: dict):
        self.inserted_payload = payload
        return self

    def execute(self):
        if self.inserted_payload is not None:
            return SimpleNamespace(data=[{"id": 101, **self.inserted_payload}])
        if self.table_name == "patients":
            return SimpleNamespace(data=[{"id": 1}] if self.filter_id == 1 else [])
        if self.table_name == "medications":
            return SimpleNamespace(data=[{"id": 1}] if self.filter_id == 1 else [])
        return SimpleNamespace(data=[])


class FakeSupabase:
    def table(self, table_name: str):
        return FakeQuery(table_name)


def test_create_prescription_valid(monkeypatch):
    monkeypatch.setattr(prescriptions_router, "get_supabase", lambda: FakeSupabase())
    future_date = (date.today() + timedelta(days=30)).isoformat()

    response = client.post(
        "/prescriptions",
        json={
            "patient_id": 1,
            "medication_id": 1,
            "dosage": '500 מ"ג, פעמיים ביום',
            "quantity": 10,
            "doctor_name": 'ד"ר יעל לוי',
            "expiration_date": future_date,
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["prescription"]["status"] == "Active"
    assert body["prescription"]["quantity"] == 10


def test_create_prescription_zero_quantity(monkeypatch):
    monkeypatch.setattr(prescriptions_router, "get_supabase", lambda: FakeSupabase())
    future_date = (date.today() + timedelta(days=30)).isoformat()

    response = client.post(
        "/prescriptions",
        json={
            "patient_id": 1,
            "medication_id": 1,
            "dosage": '500 מ"ג',
            "quantity": 0,
            "doctor_name": 'ד"ר יעל לוי',
            "expiration_date": future_date,
        },
    )

    assert response.status_code == 422


def test_create_prescription_past_date(monkeypatch):
    monkeypatch.setattr(prescriptions_router, "get_supabase", lambda: FakeSupabase())
    past_date = (date.today() - timedelta(days=1)).isoformat()

    response = client.post(
        "/prescriptions",
        json={
            "patient_id": 1,
            "medication_id": 1,
            "dosage": '500 מ"ג',
            "quantity": 10,
            "doctor_name": 'ד"ר יעל לוי',
            "expiration_date": past_date,
        },
    )

    assert response.status_code == 422


def test_create_prescription_unknown_patient(monkeypatch):
    monkeypatch.setattr(prescriptions_router, "get_supabase", lambda: FakeSupabase())
    future_date = (date.today() + timedelta(days=30)).isoformat()

    response = client.post(
        "/prescriptions",
        json={
            "patient_id": 999,
            "medication_id": 1,
            "dosage": '500 מ"ג',
            "quantity": 10,
            "doctor_name": 'ד"ר יעל לוי',
            "expiration_date": future_date,
        },
    )

    assert response.status_code == 404