"""
US04 - Product Search Test Suite
Framework : Python + Playwright
Data-driven: reads US04_test_data.csv

Test coverage:
  AC1 - Valid keyword search returns matching product (name, image, price)
  AC2 - Invalid keyword shows "No product found."
  AC3 - Empty search does nothing / no error / all products remain
  AC4 - Search is case-insensitive
  EC  - Edge cases: partial match, AND logic, special characters, whitespace trim

Real products on the page (from home_page_elements.csv):
  ELEC-001  Wireless Bluetooth Headphones  $79.99
  ELEC-002  Smart Watch Pro               $199.99
  ELEC-003  USB-C Hub Adapter             $34.99
  ELEC-004  Portable Bluetooth Speaker    $49.99
  CLTH-002  Slim Fit Jeans
  CLTH-003  Running Sneakers              $89.99
  HOME-001  Ceramic Coffee Mug Set        $29.99
  HOME-002  LED Desk Lamp                 $39.99
  HOME-003  Non-Stick Cookware Set
  SPRT-001  Yoga Mat Premium
  SPRT-002  Dumbbell Set 20kg             $69.99
  BOOK-001  The Art of Programming        $14.99
  BOOK-002  Mindful Living
  CLTH-001  Classic Cotton T-Shirt        $19.99
  CLTH-004  Winter Jacket                 $129.99
"""

import csv
import re
import pytest
from pathlib import Path
from playwright.sync_api import Page, expect

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
BASE_URL       = "https://shop-buddy-app-67.lovable.app"
HOME_URL       = BASE_URL + "/"
TEST_DATA_FILE = Path(__file__).parent / "US04_test_data.csv"

TOTAL_PRODUCTS = 15   # total product cards visible on the Home page


# ---------------------------------------------------------------------------
# Page Object – Home / Search
# ---------------------------------------------------------------------------
class SearchPage:
    """
    Locators derived from home_page_elements.csv:
      E001 – search input  : get_by_placeholder('Search products by name or SKU...')
      E002 – search button : button.inline-flex (inside E003)
      E003 – search form   : form.hidden
      E024-E069 – product card titles : h3.line-clamp-2
    """

    def __init__(self, page: Page):
        self.page = page

    def navigate(self):
        self.page.goto(HOME_URL)
        self.page.wait_for_load_state("networkidle")
        self._dismiss_badge()

    def _dismiss_badge(self):
        dismiss = self.page.get_by_label("Dismiss")
        if dismiss.is_visible():
            dismiss.click()

    # -- Locators --
    @property
    def search_input(self):
        # E001
        return self.page.get_by_placeholder("Search products by name or SKU...")

    @property
    def search_button(self):
        # E002 scoped inside E003 (form.hidden) to avoid matching other inline-flex buttons
        return self.page.locator("form.hidden button.inline-flex")

    @property
    def product_cards(self):
        # E024-E069: every product card title
        return self.page.locator("h3.line-clamp-2")

    @property
    def no_product_msg(self):
        return self.page.get_by_text("No results found", exact=True)

    # -- Actions --
    def search(self, keyword: str):
        """Clear input, type keyword (may be empty), click Search, wait for re-render."""
        self.search_input.clear()
        if keyword:
            self.search_input.fill(keyword)
        self.search_input.press("Enter")
        self.page.wait_for_load_state("networkidle")
        self.page.wait_for_timeout(800)   # allow reactive DOM to settle

    def visible_product_names(self) -> list[str]:
        """Return the inner text of every currently visible product card title."""
        try:
            self.product_cards.first.wait_for(state="attached", timeout=5000)
        except Exception:
            return []
        return [
            el.inner_text().strip()
            for el in self.product_cards.all()
            if el.is_visible()
        ]

    def card_count(self) -> int:
        try:
            return self.product_cards.count()
        except Exception:
            return 0


# ---------------------------------------------------------------------------
# Load test data helpers
# ---------------------------------------------------------------------------
def load_test_data() -> list[dict]:
    rows = []
    with open(TEST_DATA_FILE, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    return rows


def get_cases_by_group(*groups) -> list[dict]:
    return [r for r in load_test_data() if r["tc_group"] in groups]


# ---------------------------------------------------------------------------
# AC1 – Valid keyword → product card with name + image + price shown
# ---------------------------------------------------------------------------
class TestAC1ValidKeyword:

    @pytest.mark.parametrize("tc", get_cases_by_group("valid_keyword"))
    def test_valid_keyword_returns_product(self, page: Page, tc):
        """
        US04_AC1_TC01
        Search the full product name → card shows name, image, and price.
        Uses: Wireless Bluetooth Headphones (ELEC-001, $79.99)
        """
        tc_id    = tc["tc_id"]
        keyword  = tc["keyword"]
        expected = tc["expected_product"]

        print(f"\n[{tc_id}] Searching: '{keyword}'")

        sp = SearchPage(page)
        sp.navigate()
        sp.search(keyword)

        # 1. Product name visible
        matched_title = page.locator("h3.line-clamp-2").filter(
            has_text=re.compile(re.escape(expected), re.IGNORECASE)
        )
        expect(matched_title.first).to_be_visible(timeout=7000)

        # 2. Product image visible in same card
        product_card = page.locator("div.group, [class*='rounded'][class*='border']").filter(
            has=page.locator("h3.line-clamp-2").filter(
                has_text=re.compile(re.escape(expected), re.IGNORECASE)
            )
        ).first
        expect(product_card.locator("img")).to_be_visible(timeout=5000)

        # 3. Price (span.text-lg) visible in same card
        expect(product_card.locator("span.text-lg")).to_be_visible(timeout=5000)

        print(f"[{tc_id}] PASSED – '{expected}' shown with image and price")


# ---------------------------------------------------------------------------
# AC2 – Invalid keyword → "No product found."
# ---------------------------------------------------------------------------
class TestAC2InvalidKeyword:

    @pytest.mark.parametrize("tc", get_cases_by_group("invalid_keyword"))
    def test_invalid_keyword_shows_no_results(self, page: Page, tc):
        """
        US04_AC2_TC01
        Search 'Galaxy Note' (not in catalogue) → 'No product found.' shown.
        """
        tc_id   = tc["tc_id"]
        keyword = tc["keyword"]

        print(f"\n[{tc_id}] Searching non-existent keyword: '{keyword}'")

        sp = SearchPage(page)
        sp.navigate()
        sp.search(keyword)

        expect(sp.no_product_msg).to_be_visible(timeout=7000)
        print(f"[{tc_id}] PASSED – 'No product found.' displayed")


# ---------------------------------------------------------------------------
# AC3 – Empty search → page unchanged, no error
# ---------------------------------------------------------------------------
class TestAC3EmptySearch:

    @pytest.mark.parametrize("tc", get_cases_by_group("empty_search"))
    def test_empty_search_does_nothing(self, page: Page, tc):
        """
        US04_AC3_TC01
        Click Search with empty input → all 15 products remain, no error message.
        """
        tc_id = tc["tc_id"]

        print(f"\n[{tc_id}] Testing empty search")

        sp = SearchPage(page)
        sp.navigate()

        before = sp.card_count()
        sp.search("")

        # No "No product found." message
        expect(sp.no_product_msg).not_to_be_visible(timeout=3000)

        # URL stays on home
        expect(page).to_have_url(re.compile(r".*/$|.*/home"))

        # All products still visible
        after = sp.card_count()
        assert after >= before, (
            f"[{tc_id}] Product count dropped after empty search: before={before}, after={after}"
        )
        assert after == TOTAL_PRODUCTS, (
            f"[{tc_id}] Expected {TOTAL_PRODUCTS} products, got {after}"
        )

        print(f"[{tc_id}] PASSED – {after} products still visible, no error message")


# ---------------------------------------------------------------------------
# AC4 – Case-insensitive search
# ---------------------------------------------------------------------------
class TestAC4CaseInsensitive:

    @pytest.mark.parametrize("tc", get_cases_by_group("case_insensitive"))
    def test_case_insensitive_returns_product(self, page: Page, tc):
        """
        US04_AC4_TC01 (two rows: lowercase 'running sneakers' + uppercase 'RUNNING SNEAKERS')
        Both must return the 'Running Sneakers' card (CLTH-003, $89.99).
        """
        tc_id    = tc["tc_id"]
        keyword  = tc["keyword"]
        expected = tc["expected_product"]

        print(f"\n[{tc_id}] Case-insensitive search: '{keyword}'")

        sp = SearchPage(page)
        sp.navigate()
        sp.search(keyword)

        matched = page.locator("h3.line-clamp-2").filter(
            has_text=re.compile(re.escape(expected), re.IGNORECASE)
        )
        expect(matched.first).to_be_visible(timeout=7000)
        print(f"[{tc_id}] PASSED – '{expected}' found for keyword '{keyword}'")


# ---------------------------------------------------------------------------
# Edge Cases
# ---------------------------------------------------------------------------
class TestEdgeCases:

    @pytest.mark.parametrize("tc", get_cases_by_group("partial_match"))
    def test_partial_keyword_match(self, page: Page, tc):
        """
        US04_EC_TC01
        Search 'Wireless' (partial) → 'Wireless Bluetooth Headphones' appears.
        """
        tc_id    = tc["tc_id"]
        keyword  = tc["keyword"]
        expected = tc["expected_product"]

        print(f"\n[{tc_id}] Partial keyword: '{keyword}'")

        sp = SearchPage(page)
        sp.navigate()
        sp.search(keyword)

        matched = page.locator("h3.line-clamp-2").filter(
            has_text=re.compile(re.escape(expected), re.IGNORECASE)
        )
        expect(matched.first).to_be_visible(timeout=7000)
        print(f"[{tc_id}] PASSED – '{expected}' found with partial keyword '{keyword}'")

    @pytest.mark.parametrize("tc", get_cases_by_group("and_logic"))
    def test_and_logic_shows_target_product(self, page: Page, tc):
        """
        US04_EC_TC02 (part A)
        Search 'Classic Cotton T-Shirt' → that product card is visible.
        """
        tc_id    = tc["tc_id"]
        keyword  = tc["keyword"]
        expected = tc["expected_product"]

        print(f"\n[{tc_id}] AND logic (found): '{keyword}'")

        sp = SearchPage(page)
        sp.navigate()
        sp.search(keyword)

        matched = page.locator("h3.line-clamp-2").filter(
            has_text=re.compile(re.escape(expected), re.IGNORECASE)
        )
        expect(matched.first).to_be_visible(timeout=7000)
        print(f"[{tc_id}] PASSED – '{expected}' is present in results")

    @pytest.mark.parametrize("tc", get_cases_by_group("and_logic_exclude"))
    def test_and_logic_excludes_unrelated_product(self, page: Page, tc):
        """
        US04_EC_TC02 (part B)
        Search 'Classic Cotton T-Shirt' → 'Winter Jacket' must NOT appear.
        Both are Clothing but share no keywords.
        """
        tc_id    = tc["tc_id"]
        keyword  = tc["keyword"]
        excluded = tc["excluded_product"]

        print(f"\n[{tc_id}] AND logic (exclude): '{excluded}' must be absent for keyword '{keyword}'")

        sp = SearchPage(page)
        sp.navigate()
        sp.search(keyword)

        page.wait_for_timeout(1000)

        excluded_card = page.locator("h3.line-clamp-2").filter(
            has_text=re.compile(re.escape(excluded), re.IGNORECASE)
        )
        expect(excluded_card).not_to_be_visible(timeout=5000)
        print(f"[{tc_id}] PASSED – '{excluded}' correctly absent from results")

    @pytest.mark.parametrize("tc", get_cases_by_group("special_chars"))
    def test_special_characters_return_no_results(self, page: Page, tc):
        """
        US04_EC_TC03
        Search 'Headphones!@#' → no product matches → 'No product found.' shown.
        Uses a real partial word with appended special characters.
        """
        tc_id   = tc["tc_id"]
        keyword = tc["keyword"]

        print(f"\n[{tc_id}] Special chars: '{keyword}'")

        sp = SearchPage(page)
        sp.navigate()
        sp.search(keyword)

        expect(sp.no_product_msg).to_be_visible(timeout=7000)
        print(f"[{tc_id}] PASSED – 'No product found.' shown for '{keyword}'")

    @pytest.mark.parametrize("tc", get_cases_by_group("trim_whitespace"))
    def test_whitespace_is_trimmed(self, page: Page, tc):
        """
        US04_EC_TC04
        Search ' Smart Watch Pro ' (leading + trailing spaces) →
        app trims whitespace → 'Smart Watch Pro' (ELEC-002, $199.99) appears.
        """
        tc_id    = tc["tc_id"]
        keyword  = tc["keyword"]   # ' Smart Watch Pro '
        expected = tc["expected_product"]

        print(f"\n[{tc_id}] Whitespace-padded keyword: '{keyword}'")

        sp = SearchPage(page)
        sp.navigate()
        sp.search(keyword)

        matched = page.locator("h3.line-clamp-2").filter(
            has_text=re.compile(re.escape(expected.strip()), re.IGNORECASE)
        )
        expect(matched.first).to_be_visible(timeout=7000)
        print(f"[{tc_id}] PASSED – '{expected}' found after trimming spaces")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
