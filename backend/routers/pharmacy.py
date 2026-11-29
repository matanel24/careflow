"""Pharmacy screen API (Story #20 "View patient's active prescriptions").

Uses the shared prescriptions table (created by Noam in database/migrations/002_prescriptions.sql).
"""
from datetime import date

from fastapi import APIRouter, HTTPException
from db import get_supabase

router = APIRouter(prefix="/pharmacy", tags=["pharmacy"])

STATUS_FILTERS = {"Active", "Dispensed", "All"}

PRESCRIPTION_COLUMNS = (
    "id, created_at, medication_id, dosage, quantity, doctor_name, expiration_date, "
    "status, dispensed_at, dispensed_by, medications(name, stock_quantity)"
)


@router.get("/prescriptions")
def get_patient_prescriptions(id_number: str, status: str = "Active"):
    """Prescriptions of one patient, found by ID number (ת"ז).

    status=Active (default): only Active prescriptions whose expiration date has not passed.
    status=Dispensed: only dispensed prescriptions. status=All: everything.
    """
    id_number = id_number.strip()
    if not id_number:
        raise HTTPException(status_code=400, detail="יש להזין מספר תעודת זהות")
    if status not in STATUS_FILTERS:
        raise HTTPException(status_code=400, detail="סטטוס לא חוקי. אפשר: Active, Dispensed, All")

    supabase = get_supabase()  # raises 503 if .env is missing
    try:
        patients = (
            supabase.table("patients")
            .select("id, full_name, id_number")
            .eq("id_number", id_number)
            .limit(1)
            .execute()
        ).data
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"שגיאה בחיפוש המטופל: {e}")

    if not patients:
        raise HTTPException(status_code=404, detail="לא נמצא מטופל עם תעודת הזהות הזו")
    patient = patients[0]

    try:
        query = (
            supabase.table("prescriptions")
            .select(PRESCRIPTION_COLUMNS)
            .eq("patient_id", patient["id"])
        )
        if status != "All":
            query = query.eq("status", status)
        rows = query.order("created_at", desc=True).execute().data
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"שגיאה בטעינת המרשמים: {e}")

    today = date.today().isoformat()
    if status == "Active":
        # A prescription past its expiration date can no longer be dispensed
        rows = [r for r in rows if str(r["expiration_date"]) >= today]

    prescriptions = []
    for r in rows:
        med = r.get("medications") or {}
        stock = med.get("stock_quantity") or 0
        prescriptions.append({
            "id": r["id"],
            "issue_date": str(r["created_at"])[:10],
            "medication_id": r["medication_id"],
            "medication_name": med.get("name"),
            "dosage": r["dosage"],
            "quantity": r["quantity"],
            "doctor_name": r["doctor_name"],
            "expiration_date": r["expiration_date"],
            "status": r["status"],
            "dispensed_at": r.get("dispensed_at"),
            "dispensed_by": r.get("dispensed_by"),
            "stock_quantity": stock,
            "in_stock": stock >= r["quantity"],
        })

    return {
        "patient": {"full_name": patient["full_name"], "id_number": patient["id_number"]},
        "prescriptions": prescriptions,
    }
