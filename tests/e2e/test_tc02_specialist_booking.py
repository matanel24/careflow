"""Azure DevOps Test Case TC02 - Symptom check recommends a specialist and books the
next free slot.

Stories: #9 (AI recommends a specialty) and #128 (book the next free slot from the
recommendation).

Pre-conditions: `docker compose up` is running. With a working GEMINI_API_KEY the AI picks
the specialty; without it the system falls back to family medicine (also a pass, that
fallback is part of story #9).
Test data: symptoms "כאב בברך כשאני עולה במדרגות כבר שבועיים", patient "E2E-<time> TC02".
Post-conditions: one new appointment for patient "E2E-<time> TC02" in the doctor's next
free slot. This is the only test that cannot use a 2027 date, because story #128 is
about the NEAREST free slot. Delete it afterwards with:
    delete from appointments where patient_name like 'E2E-%';
"""
import re

import requests
from playwright.sync_api import Page, expect

# Must match DOCTORS in frontend/src/components/Appointments.jsx
DOCTOR_FOR_SPECIALTY = {"רפואת משפחה": 'ד"ר רפאל', "אורטופדיה": 'ד"ר כהן', "עיניים": 'ד"ר לוי'}


def test_tc02_symptom_check_books_next_free_slot(page: Page, api_url, unique):
    patient = f"{unique} TC02"

    # Step 1: open the symptom checker and describe a regular (non-emergency) symptom
    page.goto("/")
    page.get_by_role("button", name="בדיקת סימפטומים").click()
    page.get_by_placeholder("לדוגמה: כאב בברך").fill("כאב בברך כשאני עולה במדרגות כבר שבועיים")
    page.get_by_role("button", name="בדוק", exact=True).click()

    # Expected: one of the clinic's specialties, a reason, a disclaimer, no emergency warning
    recommendation = page.get_by_text(re.compile(r"^מומלץ לפנות ל: "))
    expect(recommendation).to_be_visible(timeout=20_000)  # the AI may take up to 10 s
    specialty = recommendation.inner_text().split(":", 1)[1].strip()
    assert specialty in DOCTOR_FOR_SPECIALTY, f"unknown specialty: {specialty}"
    doctor = DOCTOR_FOR_SPECIALTY[specialty]
    expect(page.get_by_text("זו אינה אבחנה רפואית")).to_be_visible()
    expect(page.get_by_role("alert")).to_have_count(0)

    # Step 2: press "קבע תור ב<specialty>"
    page.get_by_role("button", name=f"קבע תור ב{specialty}").click()

    # Expected: the appointments screen opens with this specialty and doctor preselected,
    # and the first button is the doctor's nearest free slot (same as the API says)
    expect(page.get_by_role("heading", name=f"התורים הקרובים ב{specialty} — {doctor}")).to_be_visible()
    slots = requests.get(
        f"{api_url}/appointments/next-free", params={"doctor_name": doctor, "limit": 5}, timeout=10
    ).json()["slots"]
    assert slots, f"{doctor} has no free slot in the next 14 days"
    first = slots[0]
    booking_form = page.locator("form").filter(has=page.get_by_placeholder("ישראל ישראלי"))
    expect(booking_form.locator("select")).to_have_value(doctor)

    # Step 3: choose the first free slot
    page.get_by_role("button", name=re.compile(rf"{first['time']}$")).first.click()

    # Expected: the booking form is filled with that date and time
    expect(booking_form.locator("input[type=date]")).to_have_value(first["date"])
    expect(booking_form.locator("input[type=time]")).to_have_value(first["time"])

    # Step 4: enter the patient name and press "קבע תור"
    booking_form.get_by_placeholder("ישראל ישראלי").fill(patient)
    booking_form.get_by_role("button", name="קבע תור", exact=True).click()

    # Expected: success message, and the appointment is saved for that doctor and time
    expect(page.get_by_text(f"התור ל-{doctor} בתאריך {first['date']} בשעה {first['time']} נקבע בהצלחה!")).to_be_visible()
    expect(page.get_by_role("cell", name=patient)).to_be_visible()
    saved = [a for a in requests.get(f"{api_url}/appointments", timeout=10).json() if a["patient_name"] == patient]
    assert len(saved) == 1
    assert saved[0]["doctor_name"] == doctor
    assert saved[0]["specialty"] == specialty
