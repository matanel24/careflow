from datetime import date, datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from db import get_supabase

router = APIRouter(prefix="/visit-summaries", tags=["visit-summaries"])

CLINIC_TZ = ZoneInfo("Asia/Jerusalem")


def _extract_visit_date(appointment_time: str) -> str:
    """Convert an appointment timestamp string to YYYY-MM-DD in Israel time."""
    text = str(appointment_time or "").strip().replace(" ", "T", 1)
    if len(text) >= 3 and text[-3] in "+-" and text[-2:].isdigit():
        text += ":00"
    try:
        value = datetime.fromisoformat(text)
    except ValueError:
        return ""
    if value.tzinfo is not None:
        value = value.astimezone(CLINIC_TZ)
    return value.strftime("%Y-%m-%d")


class VisitSummaryCreate(BaseModel):
    patient_id: int = Field(..., gt=0)
    appointment_id: int | None = Field(default=None, gt=0)
    doctor_name: str | None = None
    visit_date: date | None = None
    chief_complaint: str = Field(..., min_length=1)
    clinical_findings: str = Field(..., min_length=1)
    diagnosis: str = Field(..., min_length=1)
    follow_up_instructions: str = ""

    @field_validator("chief_complaint", "clinical_findings", "diagnosis")
    @classmethod
    def must_not_be_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("שדה זה הוא חובה ואינו יכול להיות ריק")
        return cleaned


@router.get("")
def get_visit_summaries(patient_id: int | None = Query(default=None, gt=0)):
    """List clinical visit summaries ordered chronologically (newest first)."""
    try:
        supabase = get_supabase()
        query = supabase.table("visit_summaries").select(
            "id, created_at, patient_id, appointment_id, doctor_name, visit_date, "
            "chief_complaint, clinical_findings, diagnosis, follow_up_instructions"
        )
        if patient_id is not None:
            query = query.eq("patient_id", patient_id)
        rows = query.order("visit_date", desc=True).execute().data or []
        rows.sort(
            key=lambda r: (str(r.get("visit_date") or ""), str(r.get("created_at") or "")),
            reverse=True,
        )
        return rows
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"שגיאה בטעינת סיכומי הביקור: {str(e)}")


@router.post("", status_code=201)
def create_visit_summary(payload: VisitSummaryCreate):
    """Save a structured clinical visit summary and link it to the patient and appointment."""
    supabase = get_supabase()
    try:
        patient_res = (
            supabase.table("patients")
            .select("id, full_name")
            .eq("id", payload.patient_id)
            .limit(1)
            .execute()
        )
        if not patient_res.data:
            raise HTTPException(status_code=404, detail="המטופל לא נמצא במערכת")

        resolved_doctor = (payload.doctor_name or "").strip()
        resolved_date = payload.visit_date.isoformat() if payload.visit_date else ""

        if payload.appointment_id is not None:
            apt_res = (
                supabase.table("appointments")
                .select("id, patient_name, doctor_name, appointment_time, status")
                .eq("id", payload.appointment_id)
                .limit(1)
                .execute()
            )
            if not apt_res.data:
                raise HTTPException(status_code=404, detail="התור המשויך לא נמצא במערכת")
            appointment = apt_res.data[0]
            if not resolved_doctor:
                resolved_doctor = str(appointment.get("doctor_name") or "").strip()
            if not resolved_date:
                resolved_date = _extract_visit_date(appointment.get("appointment_time", ""))

        if not resolved_doctor:
            raise HTTPException(status_code=422, detail="יש לציין שם רופא מטפל")

        if not resolved_date:
            resolved_date = datetime.now(CLINIC_TZ).date().isoformat()

        record = {
            "patient_id": payload.patient_id,
            "appointment_id": payload.appointment_id,
            "doctor_name": resolved_doctor,
            "visit_date": resolved_date,
            "chief_complaint": payload.chief_complaint,
            "clinical_findings": payload.clinical_findings,
            "diagnosis": payload.diagnosis,
            "follow_up_instructions": payload.follow_up_instructions.strip(),
        }
        insert_res = supabase.table("visit_summaries").insert(record).execute()
        saved = insert_res.data[0] if insert_res.data else record

        if payload.appointment_id is not None:
            supabase.table("appointments").update({"status": "completed"}).eq(
                "id", payload.appointment_id
            ).execute()

        return {"status": "ok", "visit_summary": saved}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"שגיאה בשמירת סיכום הביקור: {str(e)}")
