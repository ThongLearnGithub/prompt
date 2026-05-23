"""
scrape_product_cart_flow.py
============================
Login → product detail → add to cart → scrape cart page.

Run locally:
    pip install playwright pandas
    python -m playwright install chromium
    python scrape_product_cart_flow.py

Outputs:
    product_detail_page_elements.csv  (refreshed)
    cart_page_elements.csv            (refreshed)
"""

import re
import pandas as pd
from playwright.sync_api import sync_playwright

BASE_URL = "https://shop-buddy-app-67.lovable.app"
EMAIL = "test.user@example.com"
PASSWORD = "P@ssword123"
PRODUCT = "Wireless Bluetooth Headphones"
OUT_PRODUCT = "product_detail_page_elements.csv"
OUT_CART = "cart_page_elements.csv"


def clean(v):
    if v is None:
        return ""
    return re.sub(r"\s+", " ", str(v).strip())[:250]


def scrape_page(page, label):
    rows = []
    seen = set()
    for tag in ["input", "button", "a", "h1", "h2", "h3", "p", "span", "label"]:
        for el in page.query_selector_all(tag):
            try:
                text = clean(el.inner_text())
                ph = clean(el.get_attribute("placeholder"))
                sig = (tag, text[:40], ph)
                if sig in seen or not el.is_visible():
                    continue
                seen.add(sig)
                if ph:
                    loc = f"page.get_by_placeholder('{ph}')"
                elif text:
                    loc = f"page.get_by_text('{text[:40]}')"
                else:
                    loc = f"page.locator('{tag}')"
                rows.append({
                    "page_label": label,
                    "page_url": page.url,
                    "html_tag": tag,
                    "visible_text": text,
                    "placeholder": ph,
                    "interaction": "click" if tag == "button" else "assert_visible",
                    "playwright_locator": loc,
                })
            except Exception:
                pass
    return rows


def login(page):
    page.goto(BASE_URL + "/login")
    page.wait_for_load_state("networkidle")
    d = page.get_by_label("Dismiss")
    if d.is_visible():
        d.click()
    page.get_by_placeholder("you@example.com").fill(EMAIL)
    page.get_by_placeholder("Enter password").fill(PASSWORD)
    page.locator("form").filter(
        has=page.get_by_placeholder("you@example.com")
    ).get_by_role("button", name="Login").click()
    page.wait_for_load_state("networkidle")


def main():
    product_rows, cart_rows = [], []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        login(page)
        page.goto(BASE_URL)
        page.wait_for_load_state("networkidle")
        page.locator("h3.line-clamp-2").filter(has_text=PRODUCT).first.click()
        page.wait_for_load_state("networkidle")
        product_rows = scrape_page(page, "product_detail")
        page.get_by_role("button", name=re.compile("Add to Cart", re.I)).click()
        page.wait_for_timeout(1000)
        page.goto(BASE_URL + "/cart")
        page.wait_for_load_state("networkidle")
        cart_rows = scrape_page(page, "cart")
        browser.close()

    for i, rows in enumerate((product_rows, cart_rows), 1):
        for j, r in enumerate(rows, 1):
            r["element_id"] = f"E{j:03d}"

    pd.DataFrame(product_rows).to_csv(OUT_PRODUCT, index=False, encoding="utf-8-sig")
    pd.DataFrame(cart_rows).to_csv(OUT_CART, index=False, encoding="utf-8-sig")
    print(f"[ok] {OUT_PRODUCT} ({len(product_rows)} rows)")
    print(f"[ok] {OUT_CART} ({len(cart_rows)} rows)")


if __name__ == "__main__":
    main()
