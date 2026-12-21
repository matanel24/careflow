"""Azure DevOps Test Case TC04 - Dispensing an active prescription lowers the stock.

Stories: #20 (view a patient's active prescriptions), #21 (dispense a prescription),
#22 (view medication stock).

Pre-conditions: `docker compose up` is running, and the fixed test medication exists.
There is no API that creates a medication, so it is created ONCE in the Supabase SQL Editor:
    insert into medications (name, dosage, stock_quantity, min_stock, batch_number, expiry_date)
    values ('E2E-TC04 תרופת בדיקה', '500mg', 10, 0, 'E2E-B1', '2027-12-31');
Test data: a new patient "E2E-<time> TC04" with a unique ID number, and an Active
prescription for 2 units of "E2E-TC04 תרופת בדיקה". Before the test a shipment of 10 is
received through the API, so the medication always has stock and a future expiry date.
Post-conditions: the prescription is Dispensed by "אביתר" and the stock is 2 lower than
before. The test patients and prescriptions can be deleted afterwards with:
    delete from prescriptions where patient_id in (select id from patients where full_name like 'E2E-%');
    delete from patients where full_name like 'E2E-%';
(If the dispensing table blocks the first delete, delete its rows for these prescriptions first.)
"""
import time
from datetime import date, timedelta

import requests
from playwright.sync_api import Page, expect

MEDICATION = "E2E-TC04 תרופת בדיקה"
QUANTITY = 2
PHARMACIST = "אביתר"


def find_test_medication(api_url):
    rows = requests.get(f"{api_url}/medications", params={"search": MEDICATION}, timeout=10).json()
    matches = [m for m in rows if m["name"] == MEDICATION]
    assert matches, (
        f'The fixed test medication "{MEDICATION}" is missing. '
        "Create it once with the SQL in this file's docstring (Supabase SQL Editor)."
    )
    return matches[0]


def test_tc04_dispensing_lowers_stock(page: Page, api_url, unique):
    # Arrange through the API (not what this test checks)
    medication = find_test_medication(api_url)
    received = requests.post(
        f"{api_url}/medications/{medication['id']}/receive",
        json={"quantity": 10, "batch_number": "E2E-B1", "expiry_date": "2027-12-31"},
        timeout=10,
    )
    assert received.status_code == 200, received.text
    stock_before = received.json()["stock_quantity"]
    stock_after = stock_before - QUANTITY

    patient_name = f"{unique} TC04"
    id_number = str(int(time.time() * 1000))[-9:]
    created_patient = requests.post(
        f"{api_url}/patients",
        json={"full_name": patient_name, "id_number": id_number, "phone": "050-0000000", "birth_date": "1990-01-01"},
        timeout=10,
    )
    assert created_patient.status_code == 200, created_patient.text
    patient_id = created_patient.json()["patient"]["id"]

    created_prescription = requests.post(
        f"{api_url}/prescriptions",
        json={
            "patient_id": patient_id,
            "medication_id": medication["id"],
            "dosage": "פעמיים ביום",
            "quantity": QUANTITY,
            "doctor_name": 'ד"ר E2E',
            "expiration_date": (date.today() + timedelta(days=30)).isoformat(),
        },
        timeout=10,
    )
    assert created_prescription.status_code == 201, created_prescription.text

    # Step 1: open the pharmacy screen as a pharmacist and search the patient's active prescriptions
    page.goto("/")
    page.get_by_role("button", name="בית מרקחת").click()
    page.locator("label", has_text="תפקיד:").locator("select").select_option("Pharmacist")
    page.locator("label", has_text="רוקח מנפק:").locator("select").select_option(PHARMACIST)
    page.get_by_placeholder("תעודת זהות של המטופל").fill(id_number)
    page.get_by_role("button", name="חפש", exact=True).click()

    # Expected: the patient's name and the Active prescription, in stock
    expect(page.get_by_text(patient_name)).to_be_visible()
    row = page.get_by_role("row").filter(has_text=MEDICATION)
    expect(row).to_have_count(1)
    expect(row.get_by_role("cell", name="פעיל", exact=True)).to_be_visible()
    expect(row.get_by_role("cell", name="כן", exact=True)).to_be_visible()

    # Step 2: press "נפק" on that row
    row.get_by_role("button", name="נפק", exact=True).click()

    # Expected: success message with the new stock; the row is now Dispensed by the pharmacist
    expect(page.get_by_text(f"{MEDICATION} נופק. נשארו במלאי: {stock_after}")).to_be_visible()
    expect(row.get_by_role("cell", name="נופק", exact=True)).to_be_visible()
    expect(row.get_by_text(f'נופק ע"י {PHARMACIST}')).to_be_visible()

    # Step 3: search the Active prescriptions again
    page.get_by_role("button", name="חפש", exact=True).click()

    # Expected: the prescription is no longer in the active list
    expect(page.get_by_text("אין למטופל מרשמים פעילים בתוקף.")).to_be_visible()

    # Step 4: open the stock screen and search the medication
    page.get_by_role("button", name="מלאי תרופות").click()
    page.get_by_placeholder("חיפוש לפי שם תרופה").fill(MEDICATION)
    page.get_by_role("button", name="חפש", exact=True).click()

    # Expected: the stock of the medication is 2 lower than before
    stock_row = page.get_by_role("row").filter(has_text=MEDICATION)
    expect(stock_row).to_have_count(1)
    expect(stock_row.get_by_role("cell", name=str(stock_after), exact=True).first).to_be_visible()

    # And the API agrees: the prescription is saved as Dispensed by the pharmacist
    dispensed = requests.get(
        f"{api_url}/pharmacy/prescriptions", params={"id_number": id_number, "status": "Dispensed"}, timeout=10
    ).json()["prescriptions"]
    assert len(dispensed) == 1
    assert dispensed[0]["dispensed_by"] == PHARMACIST
    assert find_test_medication(api_url)["stock_quantity"] == stock_after
