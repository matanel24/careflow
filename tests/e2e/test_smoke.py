"""Smoke test: the site opens and the frontend is connected to the backend.

Not one of the 10 Azure DevOps Test Cases; it only proves the setup works.
"""
from playwright.sync_api import Page, expect


def test_site_opens_and_backend_is_connected(page: Page):
    page.goto("/")

    expect(page.get_by_role("heading", name="CareFlow")).to_be_visible()
    expect(page.get_by_text("מחובר (ok)")).to_be_visible()
    expect(page.get_by_role("button", name="בית מרקחת")).to_be_visible()
