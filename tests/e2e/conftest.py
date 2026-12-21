"""Shared fixtures for the CareFlow end-to-end (system) tests.

The tests drive the REAL running site in a browser (Playwright), so start it first:
    docker compose up -d --build

Settings (environment variables, all optional):
    E2E_BASE_URL       frontend address, default http://localhost:5173
    E2E_API_URL        backend address,  default http://localhost:8000
    E2E_CHROMIUM_PATH  use an already installed Chromium instead of `playwright install`
"""
import os
import time

import pytest
import requests

BASE_URL = os.environ.get("E2E_BASE_URL", "http://localhost:5173").rstrip("/")
API_URL = os.environ.get("E2E_API_URL", "http://localhost:8000").rstrip("/")


@pytest.fixture(scope="session", autouse=True)
def site_is_running():
    """Stop with one clear message instead of 10 confusing failures when the site is down."""
    try:
        response = requests.get(f"{API_URL}/health", timeout=5)
        response.raise_for_status()
    except requests.RequestException as error:
        pytest.exit(
            f"The CareFlow backend is not reachable at {API_URL}/health ({error}). "
            "Run `docker compose up -d --build` first.",
            returncode=2,
        )


@pytest.fixture(scope="session")
def base_url():
    """Frontend address. pytest-playwright uses it, so page.goto("/") opens the site."""
    return BASE_URL


@pytest.fixture(scope="session")
def api_url():
    """Backend address, for preparing test data and checking results through the API."""
    return API_URL


@pytest.fixture
def unique():
    """A fresh prefix for every name a test creates, e.g. "E2E-1734300000123".

    The tests write to the real Supabase database, so every patient, medication or
    appointment they create starts with this prefix: it never clashes with real data
    and it is easy to find and delete later.
    """
    return f"E2E-{int(time.time() * 1000)}"


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    """Hebrew right-to-left UI, Israel time, a normal laptop screen."""
    return {
        **browser_context_args,
        "locale": "he-IL",
        "timezone_id": "Asia/Jerusalem",
        "viewport": {"width": 1366, "height": 900},
    }


@pytest.fixture(scope="session")
def browser_type_launch_args(browser_type_launch_args):
    chromium_path = os.environ.get("E2E_CHROMIUM_PATH")
    if chromium_path:
        return {**browser_type_launch_args, "executable_path": chromium_path}
    return browser_type_launch_args
