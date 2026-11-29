from datetime import date
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from db import get_supabase

router = APIRouter(prefix="/prescriptions", tags=["prescriptions"])


class PrescriptionCreate(BaseModel):
    patient_id: int = Field(..., gt=0)
    medication_id: int = Field(..., gt=0)
    dosage: str = Field(..., min_length=1)
    quantity: int
    doctor_name: str = Field(..., min_length=1)
    expiration_date: date

    @field_validator("dosage", "doctor_name")
    @classmethod
    def not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("שדה חובה אינו יכול להיות ריק")
        return cleaned

    @field_validator("quantity")
    @classmethod
    def validate_quantity(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("הכמות לניפוק חייבת להיות מספר שלם גדול מ-0")
        return value

    @field_validator("expiration_date")
    @classmethod
    def validate_expiration_date(cls, value: date) -> date:
        if value <= date.today():
            raise ValueError("תאריך התוקף של המרשם חייב להיות תאריך עתידי")
        return value


@router.post("", status_code=status.HTTP_201_CREATED)
def create_prescription(prescription: PrescriptionCreate):
    supabase = get_supabase()
    try:
        patient_res = (
            supabase.table("patients")
            .select("id")
            .eq("id", prescription.patient_id)
            .execute()
        )
        if not patient_res.data:
            raise HTTPException(status_code=404, detail="המטופל שנבחר לא נמצא במערכת")

        med_res = (
            supabase.table("medications")
            .select("id")
            .eq("id", prescription.medication_id)
            .execute()
        )
        if not med_res.data:
            raise HTTPException(status_code=404, detail="התרופה שנבחרה לא נמצאה במערכת")

        payload = {
            "patient_id": prescription.patient_id,
            "medication_id": prescription.medication_id,
            "dosage": prescription.dosage.strip(),
            "quantity": prescription.quantity,
            "doctor_name": prescription.doctor_name.strip(),
            "expiration_date": prescription.expiration_date.isoformat(),
            "status": "Active",
        }
        response = supabase.table("prescriptions").insert(payload).execute()
        created = response.data[0] if response.data else payload
        return {"status": "ok", "prescription": created}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"שגיאה בשמירת המרשם: {str(e)}")