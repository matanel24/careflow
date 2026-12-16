"""Azure DevOps Test Case TC01 - Red-flag symptom shows an emergency warning.

Stories: #133 (urgent symptoms are flagged before any AI call).

Pre-conditions: `docker compose up` is running. No AI key is needed: red flags are
checked before the AI, so this test gives the same result with or without Gemini.
Test data: symptoms text "כאב חזק בחזה " + the unique E2E- prefix.
Post-conditions: one new row in ai_requests with feature "urgent_symptoms" and no model.
"""
import requests
from playwright.sync_api import Page, expect

# Exact text from backend/ai/red_flags.py (WARNING_MESSAGE)
WARNING = 'ייתכן שמדובר במצב חירום. התקשרו מיד למד"א 101 או פנו לחדר המיון הקרוב. אין לחכות לתור במרפאה.'


def test_tc01_red_flag_symptom_shows_emergency_warning(page: Page, api_url, unique):
    symptoms = f"כאב חזק בחזה {unique}"

    # Step 1: open the site and the symptom checker screen
    page.goto("/")
    page.get_by_role("button", name="בדיקת סימפטומים").click()
    expect(page.get_by_role("heading", name="בדיקת סימפטומים")).to_be_visible()

    # Step 2: describe a red-flag symptom and press "בדוק"
    page.get_by_placeholder("לדוגמה: כאב בברך").fill(symptoms)
    page.get_by_role("button", name="בדוק", exact=True).click()

    # Expected: a red emergency warning with 101 and a call link
    alert = page.get_by_role("alert")
    expect(alert).to_be_visible()
    expect(alert).to_contain_text("ייתכן מצב חירום")
    expect(alert).to_contain_text(WARNING)
    expect(alert).to_contain_text("זוהה: כאב או לחץ בחזה")
    expect(page.get_by_role("link", name="חייגו 101")).to_have_attribute("href", "tel:101")

    # Expected: no specialist recommendation and no "book" button
    expect(page.get_by_text("מומלץ לפנות ל:")).to_have_count(0)
    expect(page.get_by_role("button", name="קבע תור")).to_have_count(0)
    expect(page.get_by_text("זו אינה אבחנה רפואית")).to_be_visible()

    # Expected: the request is logged as urgent and was NOT sent to the AI model
    rows = requests.get(f"{api_url}/ai-requests", params={"limit": 20}, timeout=10).json()
    row = next((r for r in rows if r["question"] == symptoms), None)
    assert row is not None, "the red-flag request was not saved to the AI log"
    assert row["feature"] == "urgent_symptoms"
    assert row["model"] is None, "a red-flag symptom must never reach the AI model"
