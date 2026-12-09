from fastapi import APIRouter, HTTPException
from db import get_supabase

router = APIRouter(prefix="/medications", tags=["medications"])

# Only the columns the stock screen needs (Story #22, PERFORMANCE)
STOCK_COLUMNS = "id, name, dosage, stock_quantity, min_stock, batch_number, expiry_date"


@router.get("")
def get_medications(search: str | None = None):
    """Returns the medication inventory, sorted by name.

    Optional ?search=<text> filters by medication name (case-insensitive).
    """
    supabase = get_supabase()  # raises 503 if .env is missing
    try:
        query = supabase.table("medications").select(STOCK_COLUMNS)
        if search and search.strip():
            query = query.ilike("name", f"%{search.strip()}%")
        response = query.order("name", desc=False).execute()
        return response.data
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"שגיאה בטעינת המלאי: {e}")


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
