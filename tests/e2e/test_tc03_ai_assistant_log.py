"""Azure DevOps Test Case TC03 - The AI assistant answers and logs the request masked.

Stories: #106 (clinic AI assistant answers from the clinic information) and #157 (every
AI request is logged, with identifiers masked).

Pre-conditions: `docker compose up` is running with a working GEMINI_API_KEY in .env
(without a key the assistant shows the "not available" message and this test fails on
purpose: open a Bug).
Test data: name "E2E-<time>", question "מה שעות הפתיחה של המרפאה? ת"ז שלי 123456782".
Post-conditions: one new row in ai_requests for user "E2E-<time>", with the ID number
replaced by ***.
"""
import requests
from playwright.sync_api import Page, expect

ID_NUMBER = "123456782"


def test_tc03_ai_assistant_answers_and_logs_masked(page: Page, api_url, unique):
    question = f'מה שעות הפתיחה של המרפאה? ת"ז שלי {ID_NUMBER}'

    # Step 1: open "שאל את העוזר"
    page.goto("/")
    page.get_by_role("button", name="שאל את העוזר").click()
    expect(page.get_by_role("heading", name="שאל את העוזר")).to_be_visible()

    # Step 2: type a name and a question that contains an ID number, press "שלח"
    page.get_by_placeholder("שם (לא חובה)").fill(unique)
    page.get_by_placeholder("לדוגמה: מה שעות הפתיחה").fill(question)
    page.get_by_role("button", name="שלח", exact=True).click()

    # Expected: the assistant answers within the 10 s limit, with no error / fallback message
    expect(page.get_by_text("העוזר חושב...")).to_have_count(0, timeout=20_000)
    expect(page.get_by_role("alert")).to_have_count(0)
    expect(page.get_by_text("שניות", exact=False).last).to_be_visible()

    # Step 3: open the AI log
    page.get_by_role("button", name="הצג יומן בקשות AI (10 אחרונות)").click()

    # Expected: a new row for this user, answered, and the ID number is hidden
    row = page.get_by_role("row").filter(has_text=unique)
    expect(row).to_have_count(1)
    expect(row).to_contain_text("***")
    expect(row).not_to_contain_text(ID_NUMBER)
    expect(row).to_contain_text("נענה")

    # Expected (database): the saved row never contains the ID number
    rows = requests.get(f"{api_url}/ai-requests", params={"limit": 20}, timeout=10).json()
    saved = next(r for r in rows if r["user_name"] == unique)
    assert ID_NUMBER not in saved["question"] and "***" in saved["question"]
    assert ID_NUMBER not in (saved["answer"] or "")
    assert saved["status"] == "ok"
    assert saved["feature"] == "clinic_chat"
    assert saved["response_ms"] <= 10_000
