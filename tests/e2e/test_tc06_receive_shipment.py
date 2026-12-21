"""Azure DevOps Test Case TC06 (#438) - Receiving a shipment raises stock and clears low-stock alert.

Stories: #23 (receive a shipment), #24 (low stock alert).

Pre-conditions: CareFlow backend and frontend are running against Supabase.
At least one medication exists in `medications`.
"""
from datetime import date, timedelta

import requests
from playwright.sync_api import Page, expect


def pick_medication_for_shipment(api_url):
    rows = requests.get(f"{api_url}/medications", timeout=10).json()
    assert rows, "Expected at least one medication in the medications table"
    low = [m for m in rows if m["stock_quantity"] < m["min_stock"]]
    return low[0] if low else rows[0]


def test_tc06_receive_shipment_raises_stock(page: Page, api_url, unique):
    medication = pick_medication_for_shipment(api_url)
    med_id = medication["id"]
    med_name = medication["name"]
    stock_before = medication["stock_quantity"]
    qty_to_add = max(50, medication["min_stock"] - stock_before + 10)
    stock_after = stock_before + qty_to_add
    future_expiry = (date.today() + timedelta(days=365)).isoformat()

    # Step 1: open medication stock screen
    page.goto("/")
    page.get_by_role("button", name="מלאי תרופות").click()
    expect(page.get_by_role("heading", name="מלאי תרופות")).to_be_visible()

    # Step 2: fill the receive shipment form and submit
    form = page.locator("form").filter(has=page.get_by_role("heading", name="קבלת משלוח"))
    form.locator("select").select_option(str(med_id))
    form.get_by_label("כמות שהתקבלה").fill(str(qty_to_add))
    form.get_by_label("מספר אצווה").fill(unique)
    form.get_by_label("תאריך תפוגה").fill(future_expiry)
    form.get_by_role("button", name="קלוט משלוח", exact=True).click()

    # Expected: confirmation message with the new stock quantity
    expect(
        page.get_by_text(f"נקלט משלוח של {med_name}. כמות חדשה במלאי: {stock_after}")
    ).to_be_visible()

    # Step 3: verify updated stock and that it is no longer below min_stock
    rows_after = requests.get(f"{api_url}/medications", params={"search": med_name}, timeout=10).json()
    med_after = next(m for m in rows_after if m["id"] == med_id)
    assert med_after["stock_quantity"] == stock_after
    assert med_after["stock_quantity"] >= med_after["min_stock"]
    assert med_after["batch_number"] == unique
