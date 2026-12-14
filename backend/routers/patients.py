from datetime import date
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from db import get_supabase

router = APIRouter(prefix="/patients", tags=["patients"])


class PatientCreate(BaseModel):
    full_name: str = Field(..., min_length=1)
    id_number: str = Field(..., min_length=1)
    phone: str = Field(..., min_length=1)
    birth_date: date


@router.get("")
def get_patients():
    try:
        supabase = get_supabase()
        response = (
            supabase.table("patients")
            .select("id, full_name, id_number")
            .order("full_name", desc=False)
            .execute()
        )
        return response.data
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"שגיאה בטעינת רשימת המטופלים: {str(e)}")


@router.post("")
def create_patient(patient: PatientCreate):
    try:
        supabase = get_supabase()
        payload = {
            "full_name": patient.full_name.strip(),
            "id_number": patient.id_number.strip(),
            "phone": patient.phone.strip(),
            "birth_date": patient.birth_date.isoformat(),
        }
        response = supabase.table("patients").insert(payload).execute()
        return {"status": "ok", "patient": response.data[0] if response.data else payload}
    except Exception as e:
        error_msg = str(e)
        if "duplicate key" in error_msg.lower() or "23505" in error_msg:
            raise HTTPException(status_code=400, detail="מטופל עם מספר תעודת זהות זה כבר קיים במערכת")
        raise HTTPException(status_code=500, detail=f"שגיאה בשמירת המטופל: {error_msg}")


@router.get("/{patient_id}/history")
def get_patient_history(patient_id: int):
    """Return a patient's profile along with allergies, chronic conditions, and past diagnoses."""
    if patient_id <= 0:
        raise HTTPException(status_code=404, detail="המטופל לא נמצא במערכת")

    supabase = get_supabase()
    try:
        patient_res = (
            supabase.table("patients")
            .select("id, full_name, id_number, phone, birth_date")
            .eq("id", patient_id)
            .limit(1)
            .execute()
        )
        if not patient_res.data:
            raise HTTPException(status_code=404, detail="המטופל לא נמצא במערכת")

        allergies = (
            supabase.table("patient_allergies")
            .select("id, allergen, severity")
            .eq("patient_id", patient_id)
            .order("severity", desc=False)
            .execute()
            .data
        ) or []
        allergies.sort(
            key=lambda a: (0 if a.get("severity") == "critical" else 1, str(a.get("allergen") or ""))
        )

        conditions = (
            supabase.table("patient_conditions")
            .select("id, condition_name, since")
            .eq("patient_id", patient_id)
            .order("since", desc=True)
            .execute()
            .data
        ) or []
        conditions.sort(key=lambda c: str(c.get("since") or ""), reverse=True)

        diagnoses = (
            supabase.table("diagnoses")
            .select("id, diagnosis, diagnosed_at, doctor_name")
            .eq("patient_id", patient_id)
            .order("diagnosed_at", desc=True)
            .execute()
            .data
        ) or []
        diagnoses.sort(key=lambda d: str(d.get("diagnosed_at") or ""), reverse=True)

        visit_summaries = (
            supabase.table("visit_summaries")
            .select(
                "id, patient_id, appointment_id, doctor_name, visit_date, "
                "chief_complaint, clinical_findings, diagnosis, follow_up_instructions, created_at"
            )
            .eq("patient_id", patient_id)
            .order("visit_date", desc=True)
            .execute()
            .data
        ) or []
        visit_summaries.sort(
            key=lambda v: (str(v.get("visit_date") or ""), str(v.get("created_at") or "")),
            reverse=True,
        )

        return {
            "patient": patient_res.data[0],
            "allergies": allergies,
            "conditions": conditions,
            "diagnoses": diagnoses,
            "visit_summaries": visit_summaries,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"שגיאה בטעינת ההיסטוריה הרפואית: {str(e)}")