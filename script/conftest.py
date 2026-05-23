"""
conftest.py – Shared Playwright fixtures for US01 and US02 test suites.
Place this file in the same directory as US01_test_run.py and US02_test_run.py.

Install dependencies:
    pip install pytest playwright pytest-playwright
    playwright install chromium
"""

import pytest
from playwright.sync_api import Page, BrowserContext


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    """
    Override viewport and set a realistic User-Agent so the app renders
    at the expected 1280px desktop width (matching the bbox data in element CSVs).
    """
    return {
        **browser_context_args,
        "viewport": {"width": 1280, "height": 800},
        "locale": "en-US",
    }


@pytest.fixture(autouse=True)
def slow_mo_pause(page: Page):
    """
    Optional: uncomment `page.set_default_timeout` to increase timeout globally
    when running against a slower staging environment.
    """
    page.set_default_timeout(15_000)   # 15 s global timeout
    yield
