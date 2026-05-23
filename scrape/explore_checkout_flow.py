"""
explore_checkout_flow.py
========================
Simple linear flow — no recursion, no crawling, no clever tricks.

  Step 1 → Go to /login, fill credentials, submit
  Step 2 → Go to /cart, scrape all elements
  Step 3 → Click "Proceed to Checkout" button
  Step 4 → Scrape the checkout page
  Step 5 → Save two CSVs

Run on YOUR LOCAL MACHINE (the site blocks server/cloud IPs):
    pip install playwright pandas
    python -m playwright install chromium
    python explore_checkout_flow.py

Outputs:
    checkout_flow_elements.csv   — every element on cart + checkout pages
    checkout_flow_trace.csv      — step-by-step log of what happened
"""

import re
import pandas as pd
from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

# ── Config ────────────────────────────────────────────────────────────────────
BASE_URL  = "https://shop-buddy-app-67.lovable.app"
EMAIL     = "test.user@example.com"
PASSWORD  = "P@ssword123"

OUT_ELEMENTS = "checkout_flow_elements.csv"
OUT_TRACE    = "checkout_flow_trace.csv"

HEADLESS = True   # set False to watch the browser
SLOWMO   = 0      # set 500 to slow it down and watch each action

# ── Helpers ───────────────────────────────────────────────────────────────────

def clean(v):
    if v is None:
        return ""
    return re.sub(r"\s+", " ", str(v).strip())[:250]

def attr(el, a):
    try:
        return clean(el.get_attribute(a))
    except Exception:
        return ""

def txt(el):
    try:
        return clean(el.inner_text())
    except Exception:
        return ""

def box(el):
    try:
        b = el.bounding_box()
        return b or {}
    except Exception:
        return {}

def scrape_page(page, page_label):
    """Scrape every meaningful element from the current page state."""
    rows = []
    seen = set()

    for tag in ["input", "button", "a", "select", "textarea",
                "label", "h1", "h2", "h3", "p", "span", "img",
                "[role='alert']", "[class*='error']", "[class*='toast']"]:
        try:
            els = page.query_selector_all(tag)
        except Exception:
            continue

        for el in els:
            try:
                actual_tag  = el.evaluate("e => e.tagName.toLowerCase()")
                input_type  = attr(el, "type")
                el_id       = attr(el, "id")
                el_name     = attr(el, "name")
                placeholder = attr(el, "placeholder")
                aria_label  = attr(el, "aria-label")
                role        = attr(el, "role")
                data_testid = attr(el, "data-testid")
                href        = attr(el, "href")
                visible_text= txt(el)
                css_classes = clean(el.evaluate("e => e.className"))
                is_vis      = el.is_visible()
                is_dis      = False
                try:
                    is_dis = el.is_disabled()
                except Exception:
                    pass
                b           = box(el)

                # skip invisible layout noise
                if b and (b.get("width", 0) < 4 or b.get("height", 0) < 4):
                    continue

                sig = (actual_tag, el_id, el_name, placeholder, visible_text[:60], href)
                if sig in seen:
                    continue
                seen.add(sig)

                # best playwright locator
                if data_testid:
                    locator = f"page.get_by_test_id('{data_testid}')"
                elif aria_label:
                    locator = f"page.get_by_label('{aria_label}')"
                elif placeholder:
                    locator = f"page.get_by_placeholder('{placeholder}')"
                elif el_id:
                    locator = f"page.locator('#{el_id}')"
                elif visible_text and actual_tag in ("button","a","h1","h2","h3"):
                    locator = f"page.get_by_text('{visible_text[:40]}')"
                else:
                    locator = f"page.locator('{actual_tag}')"

                # interaction
                if actual_tag == "button" or input_type in ("submit", "button"):
                    interaction = "click"
                elif actual_tag == "a":
                    interaction = "click"
                elif actual_tag == "input" and input_type in ("text","email","password","number","tel","search"):
                    interaction = "fill"
                elif actual_tag == "input" and input_type == "checkbox":
                    interaction = "check"
                elif actual_tag == "select":
                    interaction = "select_option"
                elif actual_tag == "textarea":
                    interaction = "fill"
                else:
                    interaction = "assert_visible"

                rows.append({
                    "page_label":    page_label,
                    "page_url":      page.url,
                    "html_tag":      actual_tag,
                    "input_type":    input_type,
                    "id":            el_id,
                    "name":          el_name,
                    "data_testid":   data_testid,
                    "aria_label":    aria_label,
                    "role":          role,
                    "placeholder":   placeholder,
                    "href":          href,
                    "visible_text":  visible_text,
                    "css_classes":   css_classes[:120],
                    "is_visible":    is_vis,
                    "is_disabled":   is_dis,
                    "interaction":   interaction,
                    "locator":       locator,
                    "bbox_x":        round(b.get("x", 0), 1) if b else "",
                    "bbox_y":        round(b.get("y", 0), 1) if b else "",
                    "bbox_w":        round(b.get("width", 0), 1) if b else "",
                    "bbox_h":        round(b.get("height", 0), 1) if b else "",
                })
            except Exception:
                continue

    print(f"    → scraped {len(rows)} elements from [{page_label}]")
    return rows


# ── Main flow ─────────────────────────────────────────────────────────────────

def main():
    all_elements = []
    trace = []

    def log(step, action, url, result, note=""):
        print(f"  [{step}] {action} → {result}  {note}")
        trace.append({"step": step, "action": action, "url": url,
                      "result": result, "note": note})

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=HEADLESS, slow_mo=SLOWMO)
        ctx = browser.new_context(viewport={"width": 1280, "height": 900})
        page = ctx.new_page()

        # ── STEP 1: Load login page ───────────────────────────────────────
        print("\n── STEP 1: Load login page ──────────────────────────────────")
        page.goto(f"{BASE_URL}/login", wait_until="networkidle", timeout=20000)
        page.wait_for_timeout(2000)
        log(1, "goto /login", page.url, page.url)

        # ── STEP 2: Fill email ────────────────────────────────────────────
        print("\n── STEP 2: Fill email ───────────────────────────────────────")
        # Try each selector until one works
        email_filled = False
        for sel in ["input[type='email']", "input[name='email']",
                    "input[placeholder*='email' i]", "input[placeholder*='Email' i]"]:
            try:
                page.wait_for_selector(sel, timeout=3000)
                page.fill(sel, EMAIL)
                email_filled = True
                log(2, f"fill email via {sel}", page.url, "OK")
                break
            except Exception:
                continue
        if not email_filled:
            log(2, "fill email", page.url, "FAILED", "no email input found")
            print("  ✗ Could not find email input — dumping all inputs:")
            for i in page.query_selector_all("input"):
                print(f"    type={attr(i,'type')} name={attr(i,'name')} placeholder={attr(i,'placeholder')}")
            browser.close()
            return

        # ── STEP 3: Fill password ─────────────────────────────────────────
        print("\n── STEP 3: Fill password ────────────────────────────────────")
        for sel in ["input[type='password']", "input[name='password']"]:
            try:
                page.fill(sel, PASSWORD)
                log(3, f"fill password via {sel}", page.url, "OK")
                break
            except Exception:
                continue

        # ── STEP 4: Click the form submit button ──────────────────────────
        print("\n── STEP 4: Click submit ─────────────────────────────────────")
        # Dump all buttons so we can see exactly what's on the page
        all_buttons = page.query_selector_all("button")
        print(f"  Found {len(all_buttons)} buttons on login page:")
        for b in all_buttons:
            print(f"    type={attr(b,'type')} text={txt(b)!r} visible={b.is_visible()}")

        submitted = False
        # Try progressively broader selectors, all scoped inside the form
        for sel in [
            "form button[type='submit']",
            "form button:last-of-type",
            "button[type='submit']",
        ]:
            try:
                el = page.query_selector(sel)
                if el and el.is_visible():
                    el.click()
                    submitted = True
                    log(4, f"click submit via '{sel}'", page.url, "clicked")
                    break
            except Exception:
                continue

        # Last resort: press Enter in the password field
        if not submitted:
            page.focus("input[type='password']")
            page.keyboard.press("Enter")
            log(4, "submit via Enter key", page.url, "pressed Enter")

        # Wait for redirect (poll up to 8s)
        for _ in range(16):
            page.wait_for_timeout(500)
            if "login" not in page.url:
                break

        log(4, "post-submit URL check", page.url,
            "LOGGED_IN" if "login" not in page.url else "STILL_ON_LOGIN")

        if "login" in page.url:
            print("\n  ✗ LOGIN FAILED. Page content:")
            print("   ", page.inner_text("body")[:400])
            browser.close()
            return

        print(f"\n  ✓ Logged in! Now at: {page.url}")

        # ── STEP 5: Go to cart ────────────────────────────────────────────
        print("\n── STEP 5: Navigate to /cart ────────────────────────────────")
        page.goto(f"{BASE_URL}/cart", wait_until="networkidle", timeout=20000)
        page.wait_for_timeout(2000)
        log(5, "goto /cart", page.url, page.url)

        # Check we're not being asked to login again
        body_txt = page.inner_text("body")
        if "please login" in body_txt.lower():
            log(5, "cart auth check", page.url, "FAILED",
                "Cart shows 'please login' — session not carried")
            print("  ✗ Cart requires login but session was lost")
            browser.close()
            return

        print(f"  ✓ Cart loaded. Body preview: {body_txt[:150]}")

        # Scrape cart
        all_elements.extend(scrape_page(page, "cart"))

        # ── STEP 6: Find & click Proceed to Checkout ──────────────────────
        print("\n── STEP 6: Click Proceed to Checkout ────────────────────────")
        print("  All buttons on cart page:")
        for b in page.query_selector_all("button"):
            print(f"    text={txt(b)!r}  visible={b.is_visible()}  disabled={b.is_disabled()}")

        checkout_clicked = False
        for sel in [
            "button:has-text('Proceed to Checkout')",
            "button:has-text('Checkout')",
            "button:has-text('checkout')",
            "a:has-text('Checkout')",
        ]:
            try:
                el = page.query_selector(sel)
                if el and el.is_visible() and not el.is_disabled():
                    el.scroll_into_view_if_needed()
                    page.wait_for_timeout(500)
                    el.click(timeout=8000)
                    checkout_clicked = True
                    log(6, f"click checkout via '{sel}'", page.url, "clicked")
                    break
            except Exception as e:
                print(f"    tried {sel!r} → {e}")

        if not checkout_clicked:
            log(6, "click checkout", page.url, "FAILED",
                "No checkout button found/clickable")
            print("  ✗ Could not click checkout button")
            browser.close()
            _save(all_elements, trace)
            return

        # Wait for checkout page to load
        page.wait_for_timeout(3000)
        try:
            page.wait_for_url(lambda url: url != f"{BASE_URL}/cart", timeout=10000)
        except Exception:
            pass  # may already be there

        log(6, "post-checkout URL", page.url, page.url)
        print(f"  ✓ Now at: {page.url}")

        # ── STEP 7: Scrape checkout page ──────────────────────────────────
        print("\n── STEP 7: Scrape checkout page ─────────────────────────────")
        page.wait_for_timeout(2000)
        all_elements.extend(scrape_page(page, "checkout"))

        # Also print all buttons & inputs found on checkout
        print("\n  Buttons on checkout page:")
        for b in page.query_selector_all("button"):
            print(f"    text={txt(b)!r}  visible={b.is_visible()}  disabled={b.is_disabled()}")
        print("\n  Inputs on checkout page:")
        for inp in page.query_selector_all("input"):
            print(f"    type={attr(inp,'type')} name={attr(inp,'name')} placeholder={attr(inp,'placeholder')}")

        log(7, "scrape checkout page", page.url, "DONE")

        browser.close()

    _save(all_elements, trace)


def _save(elements, trace):
    if elements:
        df = pd.DataFrame(elements).reset_index(drop=True)
        df.insert(0, "element_id", [f"E{i+1:03d}" for i in range(len(df))])
        df.to_csv(OUT_ELEMENTS, index=False, encoding="utf-8-sig")
        print(f"\n✓ Elements saved → {OUT_ELEMENTS}  ({len(df)} rows)")
    else:
        print("\n✗ No elements captured")

    if trace:
        pd.DataFrame(trace).to_csv(OUT_TRACE, index=False, encoding="utf-8-sig")
        print(f"✓ Trace saved    → {OUT_TRACE}  ({len(trace)} steps)")


if __name__ == "__main__":
    main()
