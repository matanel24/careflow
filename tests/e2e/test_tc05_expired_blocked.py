"""Azure DevOps Test Case TC05 (#437) - Expired medication cannot be dispensed.

Stories: #21 (dispense a prescription), #25 (block expired medications).

Pre-conditions: CareFlow backend and frontend are running against Supabase.
An expired medication exists in `medications` (or is searched via GET /medications).
"""
import time
from datetime import date, timedelta

import requests
from playwright.sync_api import Page, expect


def find_expired_medication(api_url):
    rows = requests.get(f"{api_url}/medications", timeout=10).json()
    expired = [m for m in rows if m.get("is_expired")]
    assert expired, (
        "No expired medication found in the medications table. "
        "Insert one in Supabase SQL Editor with expiry_date < current_date."
    )
    return expired[0]


def test_tc05_expired_medication_cannot_be_dispensed(page: Page, api_url, unique):
    medication = find_expired_medication(api_url)
    med_name = medication["name"]
    stock_before = medication["stock_quantity"]

    patient_name = f"{unique} TC05"
    id_number = str(int(time.time() * 1000))[-9:]
    created_patient = requests.post(
        f"{api_url}/patients",
        json={
            "full_name": patient_name,
            "id_number": id_number,
            "phone": "050-0000000",
            "birth_date": "1990-01-01",
        },
        timeout=10,
    )
    assert created_patient.status_code == 200, created_patient.text
    patient_id = created_patient.json()["patient"]["id"]

    created_rx = requests.post(
        f"{api_url}/prescriptions",
        json={
            "patient_id": patient_id,
            "medication_id": medication["id"],
            "dosage": "פעם ביום",
            "quantity": 1,
            "doctor_name": 'ד"ר E2E',
            "expiration_date": (date.today() + timedelta(days=30)).isoformat(),
        },
        timeout=10,
    )
    assert created_rx.status_code == 201, created_rx.text

    # Step 1: open medication stock and verify the expired badge/warning
    page.goto("/")
    page.get_by_role("button", name="מלאי תרופות").click()
    page.get_by_placeholder("חיפוש לפי שם תרופה").fill(med_name)
    page.get_by_role("button", name="חפש", exact=True).click()

    med_row = page.get_by_role("row").filter(has_text=med_name).first
    expect(med_row).to_be_visible()
    expect(med_row.get_by_text("פג תוקף")).to_be_visible()

    # Step 2: open pharmacy, search the patient, and attempt to dispense
    page.get_by_role("button", name="בית מרקחת").click()
    page.locator("label", has_text="תפקיד:").locator("select").select_option("Pharmacist")
    page.locator("label", has_text="רוקח מנפק:").locator("select").select_option("אביתר")
    page.get_by_placeholder("תעודת זהות של המטופל").fill(id_number)
    page.get_by_role("button", name="חפש", exact=True).click()

    expect(page.get_by_text(patient_name)).to_be_visible()
    rx_row = page.get_by_role("row").filter(has_text=med_name).first
    expect(rx_row).to_be_visible()

    dispense_btn = rx_row.get_by_role("button", name="נפק", exact=True)
    if dispense_btn.count() > 0 and dispense_btn.is_enabled():
        dispense_btn.click()
        expect(page.get_by_text("פגת תוקף")).to_be_visible()
    else:
        expect(rx_row.get_by_text("פגת תוקף")).to_be_visible()

    # Step 3: verify stock did not change and prescription remains Active
    rows_after = requests.get(f"{api_url}/medications", params={"search": med_name}, timeout=10).json()
    med_after = next(m for m in rows_after if m["id"] == medication["id"])
    assert med_after["stock_quantity"] == stock_before

    active_rx = requests.get(
        f"{api_url}/pharmacy/prescriptions",
        params={"id_number": id_number, "status": "Active"},
        timeout=10,
    ).json()["prescriptions"]
    assert len(active_rx) == 1
