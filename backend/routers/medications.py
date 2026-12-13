from datetime import date, datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException
from db import get_supabase

router = APIRouter(prefix="/medications", tags=["medications"])

# Only the columns the stock screen needs (Story #22, PERFORMANCE)
STOCK_COLUMNS = "id, name, dosage, stock_quantity, min_stock, batch_number, expiry_date"

CLINIC_TZ = ZoneInfo("Asia/Jerusalem")


def clinic_today() -> date:
    """Today's date in Israel (a function, so tests can freeze it)."""
    return datetime.now(CLINIC_TZ).date()


def is_expired(expiry_date, today: date) -> bool:
    """Story #25: expired = the expiry date is BEFORE today. On the expiry day itself it is still valid.
    The same rule is in the SQL function dispense_prescription (011_block_expired.sql)."""
    if not expiry_date:
        return False
    return date.fromisoformat(str(expiry_date)[:10]) < today


def with_expiry_flag(medication: dict, today: date) -> dict:
    return {**medication, "is_expired": is_expired(medication.get("expiry_date"), today)}


@router.get("")
def get_medications(search: str | None = None):
    """Returns the medication inventory, sorted by name.

    Optional ?search=<text> filters by medication name (case-insensitive).
    Every row gets is_expired (Story #25), so the screen can mark it in red.
    """
    supabase = get_supabase()  # raises 503 if .env is missing
    try:
        query = supabase.table("medications").select(STOCK_COLUMNS)
        if search and search.strip():
            query = query.ilike("name", f"%{search.strip()}%")
        rows = query.order("name", desc=False).execute().data
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"שגיאה בטעינת המלאי: {e}")

    today = clinic_today()
    return [with_expiry_flag(m, today) for m in rows]


@router.get("/low-stock")
def get_low_stock_medications():
    """Story #24 "Low stock alert": medications whose stock is below their minimum.

    The Supabase client cannot compare two columns (stock_quantity < min_stock),
    so we load the few columns needed and compare in Python.
    """
    supabase = get_supabase()  # raises 503 if .env is missing
    try:
        rows = (
            supabase.table("medications")
            .select("id, name, stock_quantity, min_stock")
            .order("name", desc=False)
            .execute()
        ).data
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"שגיאה בבדיקת המלאי הנמוך: {e}")

    return [m for m in rows if (m.get("stock_quantity") or 0) < (m.get("min_stock") or 0)]
