"""
scrape_login_elements.py
========================
Scrapes all UI elements from a web page using Playwright and exports them
to a structured CSV optimised for AI-driven test-automation generation.

Usage
-----
    pip install playwright pandas
    python -m playwright install chromium
    python scrape_login_elements.py

Output
------
    login_page_elements.csv   – one row per element, ready for an AI test-writer

Tested against: https://shop-buddy-app-67.lovable.app/login
"""

import json
import re
import pandas as pd
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout

# ── Configuration ────────────────────────────────────────────────────────────

TARGET_URL   = "https://shop-buddy-app-67.lovable.app/register"
OUTPUT_FILE  = "register_page_elements.csv"
WAIT_STATE   = "networkidle"          # wait until no network requests for 500 ms
TIMEOUT_MS   = 30_000

# Elements we care about for test-automation purposes
SELECTORS = {
    "input":    "input",
    "button":   "button",
    "link":     "a",
    "form":     "form",
    "label":    "label",
    "select":   "select",
    "textarea": "textarea",
    "checkbox": "input[type='checkbox']",
    "radio":    "input[type='radio']",
    "image":    "img",
    "heading":  "h1, h2, h3",
    "text":     "p, span",
    "icon":     "[class*='icon'], svg",
    "alert":    "[role='alert'], [class*='error'], [class*='message'], [class*='toast']",
}

# ── Helpers ───────────────────────────────────────────────────────────────────

def clean(text: str | None) -> str:
    """Strip whitespace and truncate long strings."""
    if not text:
        return ""
    return re.sub(r"\s+", " ", text.strip())[:200]


def safe_attr(el, attr: str) -> str:
    try:
        return clean(el.get_attribute(attr))
    except Exception:
        return ""


def safe_text(el) -> str:
    try:
        return clean(el.inner_text())
    except Exception:
        return ""


def get_locator_strategy(el_type: str, attrs: dict) -> str:
    """
    Returns the recommended Playwright locator string an AI test-writer should use.
    Priority: data-testid → aria-label → placeholder → name → id → role → text → CSS
    """
    if attrs.get("data_testid"):
        return f"page.get_by_test_id('{attrs['data_testid']}')"
    if attrs.get("aria_label"):
        return f"page.get_by_label('{attrs['aria_label']}')"
    if attrs.get("placeholder"):
        return f"page.get_by_placeholder('{attrs['placeholder']}')"
    if attrs.get("name"):
        return f"page.locator('[name=\"{attrs['name']}\"]')"
    if attrs.get("id"):
        return f"page.locator('#{attrs['id']}')"
    if attrs.get("role"):
        label = attrs.get("visible_text") or attrs.get("aria_label") or ""
        if label:
            return f"page.get_by_role('{attrs['role']}', name='{label}')"
        return f"page.get_by_role('{attrs['role']}')"
    if attrs.get("visible_text") and el_type in ("button", "link", "heading"):
        return f"page.get_by_text('{attrs['visible_text'][:40]}')"
    css = attrs.get("css_selector", "")
    return f"page.locator('{css}')" if css else ""


def build_css_selector(tag: str, attrs: dict) -> str:
    if attrs.get("id"):
        return f"#{attrs['id']}"
    parts = [tag]
    if attrs.get("name"):
        parts.append(f"[name='{attrs['name']}']")
    if attrs.get("input_type") and tag == "input":
        parts.append(f"[type='{attrs['input_type']}']")
    css_classes = attrs.get("css_classes", "")
    if css_classes:
        first_class = css_classes.split()[0]
        parts.append(f".{first_class}")
    return "".join(parts)


def infer_element_role(tag: str, attrs: dict) -> str:
    """Map HTML tag + attributes to a semantic test role."""
    role_map = {
        "button":   "action_trigger",
        "a":        "navigation_link",
        "input":    f"input_{attrs.get('input_type', 'text')}",
        "form":     "form_container",
        "label":    "form_label",
        "select":   "dropdown",
        "textarea": "input_multiline",
        "h1":       "page_heading",
        "h2":       "section_heading",
        "h3":       "sub_heading",
        "img":      "image",
        "svg":      "icon",
        "p":        "body_text",
        "span":     "inline_text",
    }
    return role_map.get(tag, "generic_element")


def determine_interaction(el_type: str, input_type: str) -> str:
    """What action does a test-automation AI apply to this element?"""
    if el_type in ("button", "link"):
        return "click"
    if el_type == "input":
        if input_type in ("text", "email", "password", "search", "tel", "url", "number"):
            return "fill"
        if input_type == "checkbox":
            return "check/uncheck"
        if input_type == "radio":
            return "click"
        if input_type == "submit":
            return "click"
    if el_type == "select":
        return "select_option"
    if el_type == "textarea":
        return "fill"
    return "assert_visible"


def is_visible(el) -> bool:
    try:
        return el.is_visible()
    except Exception:
        return False


# ── Main scraper ──────────────────────────────────────────────────────────────

def scrape(url: str) -> list[dict]:
    records = []
    seen_signatures = set()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1280, "height": 800},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
        )
        page = context.new_page()

        print(f"[→] Loading {url} …")
        try:
            page.goto(url, wait_until=WAIT_STATE, timeout=TIMEOUT_MS)
        except PlaywrightTimeout:
            print("[!] Timeout waiting for networkidle – continuing with what loaded.")

        # Give React / JS frameworks a moment to render
        page.wait_for_timeout(2000)

        page_title = page.title()
        page_url   = page.url
        print(f"[✓] Page title: {page_title!r}  |  Final URL: {page_url}")

        element_counter = 0

        for category, selector in SELECTORS.items():
            elements = page.query_selector_all(selector)
            print(f"    [{category:>8}] found {len(elements)} element(s)")

            for el in elements:
                try:
                    tag          = el.evaluate("e => e.tagName.toLowerCase()")
                    input_type   = safe_attr(el, "type") or ("text" if tag == "input" else "")
                    el_id        = safe_attr(el, "id")
                    el_name      = safe_attr(el, "name")
                    placeholder  = safe_attr(el, "placeholder")
                    aria_label   = safe_attr(el, "aria-label")
                    aria_req     = safe_attr(el, "aria-required")
                    role         = safe_attr(el, "role")
                    data_testid  = safe_attr(el, "data-testid")
                    href         = safe_attr(el, "href")
                    alt          = safe_attr(el, "alt")
                    visible_text = safe_text(el)
                    css_classes  = clean(el.evaluate("e => e.className") or "")
                    disabled     = el.is_disabled() if category in ("input","button","select","textarea") else False
                    required     = safe_attr(el, "required") == "true" or aria_req == "true"
                    max_length   = safe_attr(el, "maxlength")
                    autocomplete = safe_attr(el, "autocomplete")
                    is_vis       = is_visible(el)

                    # Skip hidden noise (very small elements, pure layout)
                    try:
                        box = el.bounding_box()
                    except Exception:
                        box = None
                    if box and (box["width"] < 2 or box["height"] < 2):
                        continue

                    attrs = dict(
                        id=el_id, name=el_name, placeholder=placeholder,
                        aria_label=aria_label, role=role, data_testid=data_testid,
                        input_type=input_type, visible_text=visible_text,
                        css_classes=css_classes,
                    )

                    css_sel   = build_css_selector(tag, attrs)
                    attrs["css_selector"] = css_sel

                    # Deduplicate
                    sig = (tag, el_id, el_name, placeholder, visible_text[:60])
                    if sig in seen_signatures:
                        continue
                    seen_signatures.add(sig)

                    element_counter += 1
                    interaction      = determine_interaction(tag, input_type)
                    semantic_role    = infer_element_role(tag, attrs)
                    locator          = get_locator_strategy(tag, attrs)

                    record = {
                        # ── Identity ─────────────────────────────────────
                        "element_id":         f"E{element_counter:03d}",
                        "page_url":           page_url,
                        "page_section":       "login_page",   # expand for multi-page scrapes

                        # ── Element basics ───────────────────────────────
                        "html_tag":           tag,
                        "element_category":   category,
                        "semantic_role":      semantic_role,
                        "input_type":         input_type,

                        # ── Locator attributes (for AI test-writer) ──────
                        "id":                 el_id,
                        "name":               el_name,
                        "data_testid":        data_testid,
                        "css_selector":       css_sel,
                        "aria_label":         aria_label,
                        "role_attr":          role,
                        "placeholder":        placeholder,
                        "href":               href,
                        "alt_text":           alt,

                        # ── Human-readable content ───────────────────────
                        "visible_text":       visible_text,
                        "css_classes":        css_classes,

                        # ── State & constraints ──────────────────────────
                        "is_visible":         is_vis,
                        "is_disabled":        disabled,
                        "is_required":        required,
                        "max_length":         max_length,
                        "autocomplete":       autocomplete,

                        # ── AI test-writer directives ────────────────────
                        "recommended_interaction": interaction,
                        "playwright_locator":      locator,

                        # ── Geometry (helps prioritise important elements)
                        "bbox_x":    round(box["x"],  1) if box else "",
                        "bbox_y":    round(box["y"],  1) if box else "",
                        "bbox_w":    round(box["width"],  1) if box else "",
                        "bbox_h":    round(box["height"], 1) if box else "",

                        # ── Test notes (filled by human / AI later) ──────
                        "test_coverage_notes": "",
                    }
                    records.append(record)

                except Exception as exc:
                    print(f"    [!] Skipped element in [{category}]: {exc}")

        browser.close()
        print(f"\n[✓] Total unique elements captured: {len(records)}")
    return records


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    records = scrape(TARGET_URL)

    if not records:
        print("[✗] No elements found. Check the URL or network access.")
        return

    df = pd.DataFrame(records)

    # Sort: visible elements first, then by vertical position on page
    df["_sort_visible"] = df["is_visible"].apply(lambda v: 0 if v else 1)
    df["_sort_y"]       = pd.to_numeric(df["bbox_y"], errors="coerce").fillna(9999)
    df = df.sort_values(["_sort_visible", "_sort_y"]).drop(columns=["_sort_visible", "_sort_y"])
    df = df.reset_index(drop=True)
    df["element_id"] = [f"E{i+1:03d}" for i in range(len(df))]

    df.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")
    print(f"[✓] Saved → {OUTPUT_FILE}  ({len(df)} rows × {len(df.columns)} columns)")
    print(f"\nColumn list:\n  " + "\n  ".join(df.columns.tolist()))


if __name__ == "__main__":
    main()
