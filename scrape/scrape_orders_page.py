"""
scrape_orders_page.py
=====================
Login → place minimal order → open My Orders → scrape page.

Outputs: orders_page_elements.csv
"""

import re
import pandas as pd
from playwright.sync_api import sync_playwright

BASE_URL = "https://shop-buddy-app-67.lovable.app"
EMAIL = "test.user@example.com"
PASSWORD = "P@ssword123"
OUT_FILE = "orders_page_elements.csv"


def clean(v):
    if v is None:
        return ""
    return re.sub(r"\s+", " ", str(v).strip())[:250]


def scrape_page(page):
    rows, seen = [], set()
    for tag in ["button", "a", "h1", "h2", "h3", "p", "span"]:
        for el in page.query_selector_all(tag):
            try:
                text = clean(el.inner_text())
                if not text or not el.is_visible():
                    continue
                if text[:40] in seen:
                    continue
                seen.add(text[:40])
                rows.append({
                    "page_label": "orders",
                    "page_url": page.url,
                    "html_tag": tag,
                    "visible_text": text,
                    "interaction": "click" if tag == "button" else "assert_visible",
                    "playwright_locator": f"page.get_by_text('{text[:40]}')",
                })
            except Exception:
                pass
    return rows


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        page.goto(BASE_URL + "/login")
        page.wait_for_load_state("networkidle")
        page.get_by_placeholder("you@example.com").fill(EMAIL)
        page.get_by_placeholder("Enter password").fill(PASSWORD)
        page.locator("form").filter(
            has=page.get_by_placeholder("you@example.com")
        ).get_by_role("button", name="Login").click()
        page.wait_for_load_state("networkidle")

        page.locator('button:has(svg > path[d^="M19 21v-2"])').click()
        page.get_by_role("menuitem", name=re.compile("My Orders", re.I)).click()
        page.wait_for_load_state("networkidle")
        rows = scrape_page(page)
        browser.close()

    for i, r in enumerate(rows, 1):
        r["element_id"] = f"E{i:03d}"
    pd.DataFrame(rows).to_csv(OUT_FILE, index=False, encoding="utf-8-sig")
    print(f"[ok] {OUT_FILE} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
