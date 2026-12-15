from datetime import datetime, timedelta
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


SATURDAY = 5  # datetime.weekday(): the clinic is closed on Saturday


class AppointmentCreate(BaseModel):
    patient_name: str
    doctor_name: str
    specialty: str
    appointment_time: str  # e.g. "2026-11-25 10:00:00+02" or "2026-11-25T10:00"


def _parse_appointment_dt(appointment_time: str):
    """Parse an appointment timestamp into a timezone-aware Asia/Jerusalem datetime."""
    text = str(appointment_time).strip().replace(" ", "T", 1)
    # Python accepts "+02:00" but not the short "+02" that the screen sends
    if len(text) >= 3 and text[-3] in "+-" and text[-2:].isdigit():
        text += ":00"
    try:
        value = datetime.fromisoformat(text)
    except ValueError:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=CLINIC_TZ)
    return value.astimezone(CLINIC_TZ)


def _extract_date_and_time(appointment_time: str):
    """Return (YYYY-MM-DD, HH:MM) in Israel time.

    Supabase returns timestamptz in UTC (10:00+02 comes back as "...T08:00:00+00:00"),
    so times with an offset are converted to Asia/Jerusalem before comparing slots.
    Times without an offset are taken as Israel time.
    """
    value = _parse_appointment_dt(appointment_time)
    if value is None:
        return "", ""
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


def _now_in_clinic() -> datetime:
    """Current time in Israel (a function, so tests can freeze it)."""
    return datetime.now(CLINIC_TZ)


@router.get("/next-free")
def get_next_free_slots(
    doctor_name: str = Query(..., description="שם הרופא"),
    limit: int = Query(5, ge=1, le=20, description="כמה שעות להחזיר"),
    days: int = Query(14, ge=1, le=60, description="כמה ימים קדימה לחפש"),
):
    """The nearest free slots of one doctor, from now on, earliest first (story #128)."""
    try:
        existing = (
            get_supabase()
            .table("appointments")
            .select("appointment_time")
            .eq("doctor_name", doctor_name)
            .neq("status", "cancelled")
            .execute()
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    booked = {_extract_date_and_time(apt.get("appointment_time", "")) for apt in existing.data}
    now = _now_in_clinic()
    free = []
    for offset in range(days):
        day = now + timedelta(days=offset)
        if day.weekday() == SATURDAY:
            continue
        date = day.strftime("%Y-%m-%d")
        for slot in CLINIC_HOURS:
            if offset == 0 and slot <= now.strftime("%H:%M"):
                continue  # this hour has already started today
            if (date, slot) not in booked:
                free.append({"date": date, "time": slot})
                if len(free) == limit:
                    return {"doctor_name": doctor_name, "slots": free}
    return {"doctor_name": doctor_name, "slots": free}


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


@router.patch("/{appointment_id}/cancel")
def cancel_appointment(appointment_id: int):
    try:
        supabase = get_supabase()
        existing = (
            supabase.table("appointments")
            .select("*")
            .eq("id", appointment_id)
            .execute()
        )
        rows = existing.data or []
        if not rows:
            raise HTTPException(status_code=404, detail="התור לא נמצא")

        apt = rows[0]
        status = apt.get("status")
        if status in ("cancelled", "arrived"):
            raise HTTPException(
                status_code=409,
                detail="לא ניתן לבטל תור שכבר בוטל או שהמטופל כבר הגיע אליו",
            )

        apt_dt = _parse_appointment_dt(apt.get("appointment_time", ""))
        now = _now_in_clinic()
        if apt_dt is not None and apt_dt < now:
            raise HTTPException(status_code=400, detail="לא ניתן לבטל תור שעבר")

        update_payload = {
            "status": "cancelled",
            "cancelled_at": now.isoformat(),
        }
        updated = (
            supabase.table("appointments")
            .update(update_payload)
            .eq("id", appointment_id)
            .execute()
        )
        if updated.data:
            return updated.data[0]
        return {**apt, **update_payload}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
