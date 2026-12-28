"""Azure DevOps Test Case TC10 (#442) - A saved visit summary appears in the patient's medical history.

Stories: #66 (view patient medical history), #72 (document clinical visit summary).

Pre-conditions: CareFlow backend and frontend are running against Supabase.
"""
import time

import requests
from playwright.sync_api import Page, expect


def test_tc10_visit_summary_appears_in_medical_history(page: Page, api_url, unique):
    patient_name = f"{unique} TC10"
    id_number = str(int(time.time() * 1000))[-9:]
    created_patient = requests.post(
        f"{api_url}/patients",
        json={
            "full_name": patient_name,
            "id_number": id_number,
            "phone": "050-7654321",
            "birth_date": "1988-03-14",
        },
        timeout=10,
    )
    assert created_patient.status_code == 200, created_patient.text
    patient_id = created_patient.json()["patient"]["id"]

    chief_complaint = f"כאב ראש מתמשך {unique}"
    clinical_findings = "לחץ דם תקין, ללא חום"
    diagnosis = f"מיגרנה {unique}"
    follow_up = "מנוחה ומעקב בעוד שבוע"

    # Step 1: open VisitSummaryForm ("סיכום ביקור")
    page.goto("/")
    page.get_by_role("button", name="סיכום ביקור").click()
    expect(page.get_by_role("heading", name="תיעוד סיכום ביקור קליני")).to_be_visible()

    # Step 2: select patient, doctor, fill clinical fields, and save
    form = page.locator("form").filter(has=page.get_by_role("button", name="שמור וסיים סיכום ביקור"))
    form.locator("label", has_text="מטופל").locator("xpath=following-sibling::select[1]").select_option(str(patient_id))
    form.locator("label", has_text="רופא מטפל").locator("xpath=following-sibling::select[1]").select_option('ד"ר רפאל')
    form.get_by_placeholder("לדוגמה: כאבי גרון וחום מזה יומיים").fill(chief_complaint)
    form.get_by_placeholder("לדוגמה: אודם בלוע, חום 38.2, ריאות נקיות בהאזנה").fill(clinical_findings)
    form.get_by_placeholder("לדוגמה: דלקת גרון חריפה").fill(diagnosis)
    form.get_by_placeholder("לדוגמה: מנוחה, שתייה מרובה, ביקורת בעוד 5 ימים אם החום נמשך").fill(follow_up)
    form.get_by_role("button", name="שמור וסיים סיכום ביקור", exact=True).click()

    expect(page.get_by_text("סיכום הביקור נשמר בהצלחה")).to_be_visible()

    # Step 3: open MedicalHistory ("היסטוריה רפואית") and select the same patient
    page.get_by_role("button", name="היסטוריה רפואית").click()
    expect(page.get_by_role("heading", name="היסטוריה רפואית של מטופל")).to_be_visible()
    page.locator("#medical-history-patient-select").select_option(str(patient_id))

    # Step 4: verify the newly saved visit summary appears in the patient's record
    summary_card = page.get_by_test_id("visit-summary-item").filter(has_text=diagnosis)
    expect(summary_card).to_have_count(1)
    expect(summary_card.get_by_text(chief_complaint)).to_be_visible()
    expect(summary_card.get_by_text(clinical_findings)).to_be_visible()
    expect(summary_card.get_by_text(follow_up)).to_be_visible()
    expect(summary_card.get_by_text('ד"ר רפאל')).to_be_visible()
