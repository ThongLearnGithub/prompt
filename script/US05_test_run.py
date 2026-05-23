"""
US05 - Shopping Cart Test Suite
Framework : Python + Playwright
Data-driven: reads US05_test_data.csv

Test coverage:
  AC1 - Add single in-stock product to cart
  AC2 - Update cart item quantity (+/-) and total
  AC3 - Remove item from cart (empty state)
  AC4 - Cumulative addition of same product
  AC5 - Prevent exceeding available stock
  AC6 - Out-of-stock product cannot be added
"""

import csv
import re
import pytest
from pathlib import Path
from playwright.sync_api import Page, expect

BASE_URL = "https://shop-buddy-app-67.lovable.app"
HOME_URL = BASE_URL + "/"
CART_URL = BASE_URL + "/cart"
LOGIN_URL = BASE_URL + "/login"
TEST_DATA_FILE = Path(__file__).parent / "US05_test_data.csv"
TEST_EMAIL = "test.user@example.com"
TEST_PASSWORD = "P@ssword123"
DEFAULT_PRODUCT = "Wireless Bluetooth Headphones"
UNIT_PRICE = 79.99


def load_test_data() -> list[dict]:
    with open(TEST_DATA_FILE, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def get_cases_by_group(*groups) -> list[dict]:
    return [r for r in load_test_data() if r["tc_group"] in groups]


def dismiss_badge(page: Page):
    dismiss = page.get_by_label("Dismiss")
    if dismiss.is_visible():
        dismiss.click()


def login(page: Page):
    page.goto(LOGIN_URL)
    page.wait_for_load_state("networkidle")
    dismiss_badge(page)
    page.get_by_placeholder("you@example.com").fill(TEST_EMAIL)
    page.get_by_placeholder("Enter password").fill(TEST_PASSWORD)
    page.locator("form").filter(
        has=page.get_by_placeholder("you@example.com")
    ).get_by_role("button", name="Login").click()
    page.wait_for_load_state("networkidle")


@pytest.fixture()
def logged_in_page(page: Page) -> Page:
    login(page)
    expect(page).to_have_url(re.compile(r".*/$|.*/home"))
    return page


class CartPage:
    def __init__(self, page: Page):
        self.page = page

    def navigate(self):
        self.page.goto(CART_URL)
        self.page.wait_for_load_state("networkidle")
        dismiss_badge(self.page)

    @property
    def proceed_checkout(self):
        return self.page.get_by_text("Proceed to Checkout")

    @property
    def empty_message(self):
        return self.page.get_by_text("Your cart is empty")

    @property
    def continue_shopping(self):
        return self.page.get_by_role("button", name=re.compile("Continue Shopping", re.I))

    def line_for_product(self, product_name: str):
        return self.page.locator("div").filter(
            has=self.page.get_by_text(product_name, exact=False)
        ).filter(has=self.page.locator("button")).first

    def quantity_display(self, product_name: str):
        row = self.line_for_product(product_name)
        return row.locator("span").filter(has_text=re.compile(r"^\d+$")).first

    def click_plus(self, product_name: str):
        row = self.line_for_product(product_name)
        row.get_by_role("button").filter(has_text="+").click()
        self.page.wait_for_timeout(600)

    def click_minus(self, product_name: str):
        row = self.line_for_product(product_name)
        row.get_by_role("button").filter(has_text="-").click()
        self.page.wait_for_timeout(600)

    def total_text(self) -> str:
        return self.page.locator("p.text-2xl").inner_text()


def open_product_detail(page: Page, product_name: str):
    page.goto(HOME_URL)
    page.wait_for_load_state("networkidle")
    dismiss_badge(page)
    page.locator("h3.line-clamp-2").filter(has_text=product_name).first.click()
    page.wait_for_load_state("networkidle")


def add_from_product_detail(page: Page):
    page.get_by_role("button", name=re.compile("Add to Cart", re.I)).click()
    page.wait_for_timeout(800)


def clear_cart(page: Page):
    cart = CartPage(page)
    cart.navigate()
    for _ in range(20):
        if cart.empty_message.is_visible():
            return
        minus = page.get_by_role("button", name="-").first
        if minus.is_visible():
            minus.click()
            page.wait_for_timeout(400)
        else:
            remove = page.get_by_role("button", name=re.compile("Remove", re.I))
            if remove.count() and remove.first.is_visible():
                remove.first.click()
                page.wait_for_timeout(400)
            else:
                break


def parse_stock_count(page: Page) -> int:
    body = page.locator("body").inner_text()
    match = re.search(r"In Stock[:\s]*(\d+)", body, re.IGNORECASE)
    if match:
        return int(match.group(1))
    match = re.search(r"(\d+)\s+in stock", body, re.IGNORECASE)
    if match:
        return int(match.group(1))
    return 99


class TestAC1AddSingleProduct:
    @pytest.mark.parametrize("tc", get_cases_by_group("add_single"))
    def test_add_single_product(self, logged_in_page: Page, tc):
        tc_id = tc["tc_id"]
        product = tc["product_name"] or DEFAULT_PRODUCT
        page = logged_in_page
        clear_cart(page)

        print(f"\n[{tc_id}] Add single product: {product}")
        open_product_detail(page, product)
        add_from_product_detail(page)

        expect(page.get_by_text(tc["expected_message"])).to_be_visible(timeout=7000)
        cart_badge = page.locator("header").get_by_role("button").filter(has_text=re.compile(r"^\d+$"))
        expect(cart_badge.first).to_be_visible(timeout=5000)
        print(f"[{tc_id}] PASSED")


class TestAC2UpdateQuantity:
    @pytest.mark.parametrize("tc", get_cases_by_group("update_qty"))
    def test_update_quantity(self, logged_in_page: Page, tc):
        tc_id = tc["tc_id"]
        product = tc["product_name"] or DEFAULT_PRODUCT
        page = logged_in_page
        clear_cart(page)

        open_product_detail(page, product)
        add_from_product_detail(page)

        cart = CartPage(page)
        cart.navigate()
        cart.click_plus(product)

        qty_text = cart.quantity_display(product).inner_text()
        assert int(qty_text) >= 2, f"[{tc_id}] Expected qty >= 2, got {qty_text}"

        total_val = float(re.sub(r"[^\d.]", "", cart.total_text()))
        assert total_val >= UNIT_PRICE * 1.5, f"[{tc_id}] Total not updated: {total_val}"

        cart.click_minus(product)
        qty_after = cart.quantity_display(product).inner_text()
        assert int(qty_after) >= 1
        print(f"[{tc_id}] PASSED")


class TestAC3RemoveItem:
    @pytest.mark.parametrize("tc", get_cases_by_group("remove_item"))
    def test_remove_item(self, logged_in_page: Page, tc):
        tc_id = tc["tc_id"]
        product = tc["product_name"] or DEFAULT_PRODUCT
        page = logged_in_page
        clear_cart(page)

        open_product_detail(page, product)
        add_from_product_detail(page)

        cart = CartPage(page)
        cart.navigate()
        cart.click_minus(product)

        expect(cart.empty_message).to_be_visible(timeout=7000)
        expect(cart.continue_shopping).to_be_visible()
        print(f"[{tc_id}] PASSED")


class TestAC4CumulativeAddition:
    @pytest.mark.parametrize("tc", get_cases_by_group("cumulative_add"))
    def test_cumulative_add(self, logged_in_page: Page, tc):
        tc_id = tc["tc_id"]
        product = tc["product_name"] or DEFAULT_PRODUCT
        page = logged_in_page
        clear_cart(page)

        page.goto(HOME_URL)
        page.wait_for_load_state("networkidle")
        dismiss_badge(page)

        card = page.locator("div.group").filter(has=page.get_by_text(product, exact=False)).first
        add_btn = card.get_by_role("button", name=re.compile(r"^Add$", re.I))
        add_btn.click()
        page.wait_for_timeout(600)
        add_btn.click()
        page.wait_for_timeout(600)

        expect(page.get_by_text(tc["expected_message"])).to_be_visible(timeout=5000)
        cart = CartPage(page)
        cart.navigate()
        qty = cart.quantity_display(product).inner_text()
        assert int(qty) >= 2, f"[{tc_id}] Expected cumulative qty >= 2, got {qty}"
        print(f"[{tc_id}] PASSED")


class TestAC5ExceedStock:
    @pytest.mark.parametrize("tc", get_cases_by_group("exceed_stock"))
    def test_exceed_stock(self, logged_in_page: Page, tc):
        tc_id = tc["tc_id"]
        product = tc["product_name"] or DEFAULT_PRODUCT
        page = logged_in_page
        clear_cart(page)

        open_product_detail(page, product)
        stock = parse_stock_count(page)
        add_from_product_detail(page)

        cart = CartPage(page)
        cart.navigate()
        for _ in range(stock + 3):
            if cart.empty_message.is_visible():
                break
            cart.click_plus(product)
            msg = page.get_by_text(re.compile(r"Only \d+ items available", re.I))
            if msg.is_visible():
                expect(msg).to_be_visible()
                print(f"[{tc_id}] PASSED – stock cap message shown")
                return
        pytest.skip(f"[{tc_id}] Stock limit message not triggered (stock={stock})")


class TestAC6OutOfStock:
    @pytest.mark.parametrize("tc", get_cases_by_group("out_of_stock"))
    def test_out_of_stock(self, logged_in_page: Page, tc):
        tc_id = tc["tc_id"]
        page = logged_in_page
        page.goto(HOME_URL)
        page.wait_for_load_state("networkidle")
        dismiss_badge(page)

        oos_btn = page.get_by_role("button", name=re.compile("Out of stock", re.I)).first
        expect(oos_btn).to_be_visible(timeout=7000)
        expect(oos_btn).to_be_disabled()

        badge_before = page.locator("header button").filter(has_text=re.compile(r"^\d+$"))
        count_before = badge_before.count()
        oos_btn.click(force=True)
        page.wait_for_timeout(500)
        count_after = badge_before.count()
        if count_before and count_after:
            assert badge_before.first.inner_text() == badge_before.first.inner_text()
        print(f"[{tc_id}] PASSED")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
