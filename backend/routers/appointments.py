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


class BlockSlotCreate(BaseModel):
    doctor_name: str
    date: str  # YYYY-MM-DD
    slot_time: str  # HH:MM
    reason: str = ""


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


def _normalize_date_str(date_str: str) -> str:
    try:
        return datetime.strptime(str(date_str).strip(), "%Y-%m-%d").strftime("%Y-%m-%d")
    except ValueError:
        return ""


def _normalize_slot_time(slot_time: str) -> str:
    raw = str(slot_time).strip()
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(raw, fmt).strftime("%H:%M")
        except ValueError:
            continue
    return ""


def _get_blocked_set(supabase, doctor_name: str, date_str: str | None = None) -> set[tuple[str, str]]:
    query = (
        supabase.table("doctor_blocked_slots")
        .select("blocked_date, slot_time")
        .eq("doctor_name", doctor_name)
    )
    if date_str:
        query = query.eq("blocked_date", date_str)
    rows = query.execute().data or []
    blocked = set()
    for row in rows:
        d = _normalize_date_str(row.get("blocked_date", ""))
        t = _normalize_slot_time(row.get("slot_time", ""))
        if d and t:
            blocked.add((d, t))
    return blocked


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

        blocked_pairs = _get_blocked_set(supabase, doctor_name, date)
        blocked_slots = sorted(slot for _, slot in blocked_pairs)
        unavailable_slots = booked_slots | set(blocked_slots)
        available_slots = [slot for slot in CLINIC_HOURS if slot not in unavailable_slots]

        return {
            "doctor_name": doctor_name,
            "date": date,
            "available_slots": available_slots,
            "booked_slots": sorted(booked_slots),
            "blocked_slots": blocked_slots,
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
        supabase = get_supabase()
        existing = (
            supabase.table("appointments")
            .select("appointment_time")
            .eq("doctor_name", doctor_name)
            .neq("status", "cancelled")
            .execute()
        )
        blocked_pairs = _get_blocked_set(supabase, doctor_name)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    booked = {_extract_date_and_time(apt.get("appointment_time", "")) for apt in existing.data}
    unavailable = booked | blocked_pairs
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
            if (date, slot) not in unavailable:
                free.append({"date": date, "time": slot})
                if len(free) == limit:
                    return {"doctor_name": doctor_name, "slots": free}
    return {"doctor_name": doctor_name, "slots": free}


@router.get("/blocked-slots")
def list_blocked_slots(
    doctor_name: str | None = Query(None, description="סינון לפי שם רופא"),
    date: str | None = Query(None, description="סינון לפי תאריך YYYY-MM-DD"),
):
    try:
        supabase = get_supabase()
        query = supabase.table("doctor_blocked_slots").select("*")
        if doctor_name:
            query = query.eq("doctor_name", doctor_name)
        if date:
            query = query.eq("blocked_date", date)
        rows = query.order("blocked_date", desc=False).execute().data or []
        return rows
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/block-slot", status_code=201)
def block_slot(payload: BlockSlotCreate):
    norm_date = _normalize_date_str(payload.date)
    norm_time = _normalize_slot_time(payload.slot_time)
    if not norm_date or not norm_time:
        raise HTTPException(status_code=400, detail="פורמט תאריך או שעה לא תקין")

    try:
        supabase = get_supabase()
        existing_apts = (
            supabase.table("appointments")
            .select("*")
            .eq("doctor_name", payload.doctor_name)
            .neq("status", "cancelled")
            .execute()
        )
        for apt in existing_apts.data or []:
            apt_date, apt_time = _extract_date_and_time(apt.get("appointment_time", ""))
            if apt_date == norm_date and apt_time == norm_time:
                raise HTTPException(
                    status_code=409,
                    detail="לא ניתן לחסום שעה שכבר קבוע בה תור",
                )

        blocked_pairs = _get_blocked_set(supabase, payload.doctor_name, norm_date)
        if (norm_date, norm_time) in blocked_pairs:
            raise HTTPException(
                status_code=409,
                detail="השעה כבר חסומה עבור רופא זה בתאריך זה",
            )

        new_block = {
            "doctor_name": payload.doctor_name,
            "blocked_date": norm_date,
            "slot_time": norm_time,
            "reason": payload.reason.strip(),
        }
        inserted = supabase.table("doctor_blocked_slots").insert(new_block).execute()
        return inserted.data[0]
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/blocked-slots/{slot_id}")
def unblock_slot(slot_id: int):
    try:
        supabase = get_supabase()
        existing = (
            supabase.table("doctor_blocked_slots")
            .select("*")
            .eq("id", slot_id)
            .execute()
        )
        if not (existing.data or []):
            raise HTTPException(status_code=404, detail="החסימה לא נמצאה")

        supabase.table("doctor_blocked_slots").delete().eq("id", slot_id).execute()
        return {"deleted": True, "id": slot_id}
    except HTTPException:
        raise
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

        blocked_pairs = _get_blocked_set(supabase, payload.doctor_name, req_date)
        if (req_date, req_time) in blocked_pairs:
            raise HTTPException(
                status_code=409,
                detail="השעה חסומה לקביעת תורים עבור רופא זה",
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


@router.patch("/{appointment_id}/check-in")
def check_in_appointment(appointment_id: int):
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
        if status == "cancelled":
            raise HTTPException(status_code=409, detail="לא ניתן לבצע צ'ק-אין לתור מבוטל")
        if status == "arrived":
            raise HTTPException(status_code=409, detail="המטופל כבר ביצע צ'ק-אין לתור זה")

        now_iso = _now_in_clinic().isoformat()
        update_payload = {
            "status": "arrived",
            "arrived_at": now_iso,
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
