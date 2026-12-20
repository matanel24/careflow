"""Azure DevOps Test Case TC09, stories #69 #20.

A doctor's prescription appears in the pharmacy active list.

Pre-conditions:
- CareFlow backend and frontend are running.
- At least one medication exists in the `medications` table (queried via GET /medications).
- Patient is created via POST /patients with a unique `E2E-` prefix.
"""
import time
from datetime import date, timedelta

import requests
from playwright.sync_api import Page, expect


def test_tc09_prescription_reaches_pharmacy(page: Page, api_url, unique):
    # Arrange: create a unique test patient via POST /patients and pick an existing medication
    patient_name = f"{unique} TC09"
    id_number = str(int(time.time() * 1000))[-9:]
    created_patient = requests.post(
        f"{api_url}/patients",
        json={
            "full_name": patient_name,
            "id_number": id_number,
            "phone": "050-1234567",
            "birth_date": "1992-05-10",
        },
        timeout=10,
    )
    assert created_patient.status_code == 200, created_patient.text
    patient_id = created_patient.json()["patient"]["id"]

    meds_res = requests.get(f"{api_url}/medications", timeout=10)
    assert meds_res.status_code == 200, meds_res.text
    meds = meds_res.json()
    assert len(meds) > 0, "Expected at least one medication in the medications table"
    medication = meds[0]

    dosage = f'500 מ"ג {unique}'
    quantity = "2"
    expiration_date = (date.today() + timedelta(days=30)).isoformat()

    # Step 1: open base_url and navigate to PrescriptionForm ("מרשם חדש")
    page.goto("/")
    page.get_by_role("button", name="מרשם חדש").click()
    expect(page.get_by_role("heading", name="הנפקת מרשם דיגיטלי חדש")).to_be_visible()

    # Step 2: select patient, medication, dosage, quantity=2, expiration date, and save
    page.locator("label", has_text="מטופל").locator("xpath=following-sibling::select[1]").select_option(str(patient_id))
    page.locator("label", has_text="תרופה").locator("xpath=following-sibling::select[1]").select_option(str(medication["id"]))
    page.get_by_placeholder('לדוגמה: 500 מ"ג, פעמיים ביום למשך 7 ימים').fill(dosage)
    page.get_by_placeholder("14").fill(quantity)
    page.locator('input[type="date"]').fill(expiration_date)
    page.get_by_role("button", name="הנפק מרשם", exact=True).click()

    # Assert prescription creation success message
    expect(page.get_by_text("המרשם הדיגיטלי הונפק ונשמר בהצלחה בסטטוס Active!")).to_be_visible()

    # Step 3: open Pharmacy screen ("בית מרקחת") and search by the patient's ID number
    page.get_by_role("button", name="בית מרקחת").click()
    page.locator("label", has_text="תפקיד:").locator("select").select_option("Pharmacist")
    page.get_by_placeholder("תעודת זהות של המטופל").fill(id_number)
    page.get_by_role("button", name="חפש", exact=True).click()

    # Assert the patient and the exact prescription row (medication, dosage, quantity=2, Active) appear
    expect(page.get_by_text(patient_name)).to_be_visible()
    row = page.locator("tbody tr").filter(has_text=medication["name"]).filter(has_text=dosage)
    expect(row).to_have_count(1)
    expect(row.get_by_role("cell", name=quantity, exact=True)).to_be_visible()
    expect(row.get_by_role("cell", name="פעיל", exact=True)).to_be_visible()
