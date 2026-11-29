from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from db import get_supabase

router = APIRouter(prefix="/appointments", tags=["appointments"])

CLINIC_TZ = ZoneInfo("Asia/Jerusalem")

CLINIC_HOURS = [
    "09:00",
    "10:00",
    "11:00",
    "12:00",
    "13:00",
    "14:00",
    "15:00",
    "16:00",
]


class AppointmentCreate(BaseModel):
    patient_name: str
    doctor_name: str
    specialty: str
    appointment_time: str  # e.g. "2026-11-25 10:00:00+02" or "2026-11-25T10:00"


def _extract_date_and_time(appointment_time: str):
    """Return (YYYY-MM-DD, HH:MM) in Israel time.

    Supabase returns timestamptz in UTC (10:00+02 comes back as "...T08:00:00+00:00"),
    so times with an offset are converted to Asia/Jerusalem before comparing slots.
    Times without an offset are taken as Israel time.
    """
    text = str(appointment_time).strip().replace(" ", "T", 1)
    # Python accepts "+02:00" but not the short "+02" that the screen sends
    if len(text) >= 3 and text[-3] in "+-" and text[-2:].isdigit():
        text += ":00"
    try:
        value = datetime.fromisoformat(text)
    except ValueError:
        return "", ""
    if value.tzinfo is not None:
        value = value.astimezone(CLINIC_TZ)
    return value.strftime("%Y-%m-%d"), value.strftime("%H:%M")


@router.get("")
def get_appointments():
    try:
        supabase = get_supabase()
        response = (
            supabase.table("appointments")
            .select("*")
            .order("appointment_time", desc=False)
            .execute()
        )
        return response.data
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/schedule")
def get_doctor_schedule(
    doctor_name: str = Query(..., description="שם הרופא"),
    date: str = Query(..., description="תאריך בפורמט YYYY-MM-DD"),
):
    try:
        supabase = get_supabase()
        response = (
            supabase.table("appointments")
            .select("*")
            .eq("doctor_name", doctor_name)
            .neq("status", "cancelled")
            .execute()
        )

        booked_slots = set()
        for apt in response.data:
            apt_date, apt_time = _extract_date_and_time(apt.get("appointment_time", ""))
            if apt_date == date:
                booked_slots.add(apt_time)

        available_slots = [slot for slot in CLINIC_HOURS if slot not in booked_slots]

        return {
            "doctor_name": doctor_name,
            "date": date,
            "available_slots": available_slots,
            "booked_slots": sorted(booked_slots),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("", status_code=201)
def create_appointment(payload: AppointmentCreate):
    req_date, req_time = _extract_date_and_time(payload.appointment_time)
    if not req_date or not req_time:
        raise HTTPException(status_code=400, detail="פורמט תאריך/שעה לא תקין")

    try:
        supabase = get_supabase()
        existing = (
            supabase.table("appointments")
            .select("*")
            .eq("doctor_name", payload.doctor_name)
            .neq("status", "cancelled")
            .execute()
        )

        for apt in existing.data:
            apt_date, apt_time = _extract_date_and_time(apt.get("appointment_time", ""))
            if apt_date == req_date and apt_time == req_time:
                raise HTTPException(
                    status_code=409,
                    detail="השעה כבר תפוסה עבור רופא זה",
                )

        new_row = {
            "patient_name": payload.patient_name,
            "doctor_name": payload.doctor_name,
            "specialty": payload.specialty,
            "appointment_time": payload.appointment_time,
            "status": "scheduled",
        }
        inserted = supabase.table("appointments").insert(new_row).execute()
        return inserted.data[0]
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))