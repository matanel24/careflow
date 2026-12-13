"""Pharmacy screen API.

Story #20 "View patient's active prescriptions": GET /pharmacy/prescriptions
Story #21 "Dispense a prescription": POST /pharmacy/prescriptions/{id}/dispense
Story #25 "Block expired medications": an expired medication is not dispensed (HTTP 400 with the date)

Uses the shared prescriptions table (created by Noam in database/migrations/002_prescriptions.sql).
"""
import re
from datetime import date

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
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


class DispenseRequest(BaseModel):
    pharmacist_name: str


# Error codes raised by the SQL function dispense_prescription (005_dispensing.sql)
DISPENSE_ERRORS = {
    "PRESCRIPTION_NOT_FOUND": (404, "המרשם לא נמצא"),
    "ALREADY_DISPENSED": (409, "המרשם כבר נופק"),
    "NOT_ENOUGH_STOCK": (409, "אין מספיק מלאי לניפוק המרשם"),
    "PRESCRIPTION_EXPIRED": (400, "תוקף המרשם פג, אי אפשר לנפק אותו"),
}

# Story #25: raised by dispense_prescription (011_block_expired.sql) as 'MEDICATION_EXPIRED 2026-10-31'
MEDICATION_EXPIRED = re.compile(r"MEDICATION_EXPIRED (\d{4})-(\d{2})-(\d{2})")


def dispense_error(error: Exception) -> HTTPException:
    """Turn an error from the SQL function into an HTTP error with a Hebrew message."""
    text = str(error)
    expired = MEDICATION_EXPIRED.search(text)
    if expired:
        year, month, day = expired.groups()
        return HTTPException(
            status_code=400,
            detail=f"התרופה פגת תוקף ({day}/{month}/{year}), אין לנפק",
        )
    for code, (status_code, message) in DISPENSE_ERRORS.items():
        if code in text:
            return HTTPException(status_code=status_code, detail=message)
    return HTTPException(status_code=500, detail=f"שגיאה בניפוק המרשם: {error}")


@router.post("/prescriptions/{prescription_id}/dispense")
def dispense_prescription(prescription_id: int, request: DispenseRequest):
    """Dispense one prescription: status -> Dispensed, stock goes down, a dispensing record is saved.

    All the checks and updates run inside ONE SQL function (one transaction), so a failure
    in the middle never leaves the prescription and the stock out of sync.
    """
    pharmacist = request.pharmacist_name.strip()
    if not pharmacist:
        raise HTTPException(status_code=400, detail="יש לבחור רוקח")

    supabase = get_supabase()  # raises 503 if .env is missing
    try:
        result = supabase.rpc(
            "dispense_prescription",
            {"p_prescription_id": prescription_id, "p_pharmacist": pharmacist},
        ).execute()
    except Exception as e:
        raise dispense_error(e)

    return result.data
