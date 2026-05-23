"""
scrape_guest_access.py
======================
Scrape guest home (Add button) and logged-in orders page for access-control locators.

Outputs: access_page_elements.csv
"""

import re
import pandas as pd
from playwright.sync_api import sync_playwright

BASE_URL = "https://shop-buddy-app-67.lovable.app"
EMAIL = "test.user@example.com"
PASSWORD = "P@ssword123"
OUT_FILE = "access_page_elements.csv"


def scrape_buttons(page, label):
    rows = []
    for el in page.query_selector_all("button, a, p, h1, h2"):
        try:
            text = re.sub(r"\s+", " ", (el.inner_text() or "").strip())[:80]
            if not text or not el.is_visible():
                continue
            rows.append({
                "page_label": label,
                "page_url": page.url,
                "html_tag": el.evaluate("e => e.tagName.toLowerCase()"),
                "visible_text": text,
                "interaction": "click",
                "playwright_locator": f"page.get_by_text('{text[:40]}')",
            })
        except Exception:
            pass
    return rows


def main():
    rows = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1280, "height": 800})

        page.goto(BASE_URL)
        page.wait_for_load_state("networkidle")
        rows += scrape_buttons(page, "home_guest")

        page.goto(BASE_URL + "/login")
        page.wait_for_load_state("networkidle")
        page.get_by_placeholder("you@example.com").fill(EMAIL)
        page.get_by_placeholder("Enter password").fill(PASSWORD)
        page.locator("form").filter(
            has=page.get_by_placeholder("you@example.com")
        ).get_by_role("button", name="Login").click()
        page.wait_for_load_state("networkidle")

        page.goto(BASE_URL + "/orders")
        page.wait_for_load_state("networkidle")
        rows += scrape_buttons(page, "orders_customer")

        page.goto(BASE_URL + "/admin/dashboard")
        page.wait_for_load_state("networkidle")
        rows += scrape_buttons(page, "admin_blocked")

        browser.close()

    for i, r in enumerate(rows, 1):
        r["element_id"] = f"E{i:03d}"
    pd.DataFrame(rows).to_csv(OUT_FILE, index=False, encoding="utf-8-sig")
    print(f"[ok] {OUT_FILE} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
