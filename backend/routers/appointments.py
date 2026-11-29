from fastapi import APIRouter, HTTPException, Query
from db import get_supabase

router = APIRouter(prefix="/appointments", tags=["appointments"])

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


def _extract_date_and_time(appointment_time: str):
    """Extract (YYYY-MM-DD, HH:MM) from ISO or 'YYYY-MM-DD HH:MM:SS+02' strings."""
    normalized = str(appointment_time).replace("T", " ")
    parts = normalized.split(" ")
    if len(parts) < 2:
        return "", ""
    date_part = parts[0]
    time_part = parts[1][:5]  # HH:MM
    return date_part, time_part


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