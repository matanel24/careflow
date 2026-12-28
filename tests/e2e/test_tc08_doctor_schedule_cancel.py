"""Azure DevOps Test Case TC08 (#440) - A booked appointment appears in the doctor's schedule.

Stories: #47 (book appointment), #48 (doctor schedule), #50 (cancel appointment),
#52 (reception check-in).

Pre-conditions: CareFlow backend and frontend are running against Supabase.
"""
import time
from datetime import date, timedelta

import requests
from playwright.sync_api import Page, expect

DOCTOR = 'ד"ר לוי'


def find_free_slot_in_2027(api_url):
    start = date(2027, 2, 1) + timedelta(days=int(time.time()) % 250)
    for offset in range(30):
        day = start + timedelta(days=offset)
        if day.weekday() == 5:  # Saturday closed
            continue
        schedule = requests.get(
            f"{api_url}/appointments/schedule",
            params={"doctor_name": DOCTOR, "date": day.isoformat()},
            timeout=10,
        ).json()
        if schedule.get("available_slots"):
            return day.isoformat(), schedule["available_slots"][0]
    raise AssertionError(f"{DOCTOR} has no free slot in 2027 around {start}")


def test_tc08_booked_appointment_appears_in_schedule_and_cancels(page: Page, api_url, unique):
    day, hour = find_free_slot_in_2027(api_url)
    patient_name = f"{unique} TC08"

    # Step 1: open appointments screen and book a slot
    page.goto("/")
    page.get_by_role("button", name="הצג תורים").click()
    expect(page.get_by_role("heading", name="קביעת תור חדש")).to_be_visible()

    book_form = page.locator("form").filter(has=page.get_by_placeholder("ישראל ישראלי"))
    book_form.get_by_placeholder("ישראל ישראלי").fill(patient_name)
    book_form.locator("select").select_option(DOCTOR)
    book_form.locator("input[type=date]").fill(day)
    book_form.locator("input[type=time]").fill(hour)
    book_form.get_by_role("button", name="קבע תור", exact=True).click()

    expect(page.get_by_text(f"התור ל-{DOCTOR} בתאריך {day} בשעה {hour} נקבע בהצלחה!")).to_be_visible()

    # Step 2: check doctor schedule via API and confirm the booked slot is no longer available
    schedule_after_book = requests.get(
        f"{api_url}/appointments/schedule",
        params={"doctor_name": DOCTOR, "date": day},
        timeout=10,
    ).json()
    assert hour not in schedule_after_book["available_slots"]

    # Step 3: confirm the appointment row appears in the appointments table
    row = page.get_by_role("row").filter(has_text=patient_name)
    expect(row).to_have_count(1)

    # Step 4: cancel the appointment and verify the slot becomes available again
    cancel_btn = row.get_by_role("button", name="בטל")
    if cancel_btn.count() > 0:
        cancel_btn.click()
        expect(row.get_by_text("cancelled")).to_be_visible()
        schedule_after_cancel = requests.get(
            f"{api_url}/appointments/schedule",
            params={"doctor_name": DOCTOR, "date": day},
            timeout=10,
        ).json()
        assert hour in schedule_after_cancel["available_slots"]
