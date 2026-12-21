"""Azure DevOps Test Case TC07 (#439) - Double booking of the same doctor is rejected.

Stories: #48 (doctor's schedule, no double booking) and #47 (book an appointment).

Pre-conditions: `docker compose up` is running.
Test data: doctor 'ד"ר כהן', a free hour on a weekday in 2027, patients
"E2E-<time> TC07 A" and "E2E-<time> TC07 B".
Post-conditions: exactly one appointment (patient A) in that slot; patient B was not saved.
Clean up afterwards with:  delete from appointments where patient_name like 'E2E-%';
"""
import time
from datetime import date, timedelta

import requests
from playwright.sync_api import Page, expect

DOCTOR = 'ד"ר כהן'


def find_free_slot_in_2027(api_url):
    """A weekday in 2027 (different every run) and the first hour still free there."""
    start = date(2027, 1, 3) + timedelta(days=int(time.time()) % 300)
    for offset in range(30):
        day = start + timedelta(days=offset)
        if day.weekday() == 5:  # the clinic is closed on Saturday
            continue
        schedule = requests.get(
            f"{api_url}/appointments/schedule",
            params={"doctor_name": DOCTOR, "date": day.isoformat()},
            timeout=10,
        ).json()
        if schedule.get("available_slots"):
            return day.isoformat(), schedule["available_slots"][0]
    raise AssertionError(f"{DOCTOR} has no free slot in 2027 around {start}")


def book(page: Page, patient, day, hour):
    form = page.locator("form").filter(has=page.get_by_placeholder("ישראל ישראלי"))
    form.get_by_placeholder("ישראל ישראלי").fill(patient)
    form.locator("select").select_option(DOCTOR)
    form.locator("input[type=date]").fill(day)
    form.locator("input[type=time]").fill(hour)
    form.get_by_role("button", name="קבע תור", exact=True).click()


def test_tc07_double_booking_is_rejected(page: Page, api_url, unique):
    day, hour = find_free_slot_in_2027(api_url)
    patient_a = f"{unique} TC07 A"
    patient_b = f"{unique} TC07 B"

    # Step 1: open the appointments screen
    page.goto("/")
    page.get_by_role("button", name="הצג תורים").click()
    expect(page.get_by_role("heading", name="קביעת תור חדש")).to_be_visible()

    # Step 2: book the free slot for patient A
    book(page, patient_a, day, hour)

    # Expected: success message, and the appointment is in the list
    expect(page.get_by_text(f"התור ל-{DOCTOR} בתאריך {day} בשעה {hour} נקבע בהצלחה!")).to_be_visible()
    expect(page.get_by_role("cell", name=patient_a)).to_be_visible()

    # Step 3: book the SAME doctor, date and hour for patient B
    book(page, patient_b, day, hour)

    # Expected: the error "the hour is already taken", and patient B is not in the list
    expect(page.get_by_text("השעה כבר תפוסה עבור רופא זה")).to_be_visible()
    expect(page.get_by_role("cell", name=patient_b)).to_have_count(0)

    # Expected (database): only patient A holds that slot
    saved = [a for a in requests.get(f"{api_url}/appointments", timeout=10).json() if a["patient_name"].startswith(unique)]
    assert [a["patient_name"] for a in saved] == [patient_a]

    # Expected: the slot is no longer offered in the doctor's schedule
    schedule = requests.get(
        f"{api_url}/appointments/schedule", params={"doctor_name": DOCTOR, "date": day}, timeout=10
    ).json()
    assert hour not in schedule["available_slots"]
