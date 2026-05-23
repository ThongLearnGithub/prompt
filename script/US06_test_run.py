"""
US06 - Checkout Test Suite
Framework : Python + Playwright
Data-driven: reads US06_test_data.csv

Test coverage:
  AC1 - Navigate to checkout / empty-cart business rule
  AC2 - Successful order, back-button guard, double-click guard
  AC3 - Checkout form validation (required fields, phone format, clear errors)
"""

import csv
import re
import pytest
from pathlib import Path
from playwright.sync_api import Page, expect

BASE_URL = "https://shop-buddy-app-67.lovable.app"
HOME_URL = BASE_URL + "/"
CART_URL = BASE_URL + "/cart"
CHECKOUT_URL = BASE_URL + "/checkout"
LOGIN_URL = BASE_URL + "/login"
TEST_DATA_FILE = Path(__file__).parent / "US06_test_data.csv"
TEST_EMAIL = "test.user@example.com"
TEST_PASSWORD = "P@ssword123"
DEFAULT_PRODUCT = "Wireless Bluetooth Headphones"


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


class CheckoutPage:
    def __init__(self, page: Page):
        self.page = page

    def navigate(self):
        self.page.goto(CHECKOUT_URL)
        self.page.wait_for_load_state("networkidle")
        dismiss_badge(self.page)

    @property
    def name_field(self):
        return self.page.get_by_placeholder("Your full name")

    @property
    def address_field(self):
        return self.page.get_by_placeholder("Full shipping address")

    @property
    def phone_field(self):
        return self.page.get_by_placeholder(re.compile(r"\+?\d"))

    @property
    def place_order_btn(self):
        return self.page.get_by_role("button", name=re.compile("Place Order", re.I))

    def select_cod(self):
        cod = self.page.get_by_text(re.compile("Cash on Delivery", re.I))
        if cod.is_visible():
            cod.click()

    def fill_form(self, name: str = "", address: str = "", phone: str = ""):
        if name:
            self.name_field.fill(name)
        if address:
            self.address_field.fill(address)
        if phone:
            self.phone_field.fill(phone)

    def submit(self):
        self.place_order_btn.click()
        self.page.wait_for_timeout(800)


def clear_cart(page: Page):
    page.goto(CART_URL)
    page.wait_for_load_state("networkidle")
    dismiss_badge(page)
    for _ in range(15):
        if page.get_by_text("Your cart is empty").is_visible():
            return
        minus = page.get_by_role("button", name="-").first
        if minus.is_visible():
            minus.click()
            page.wait_for_timeout(300)
        else:
            break


def add_product_to_cart(page: Page, product: str = DEFAULT_PRODUCT):
    page.goto(HOME_URL)
    page.wait_for_load_state("networkidle")
    dismiss_badge(page)
    page.locator("h3.line-clamp-2").filter(has_text=product).first.click()
    page.wait_for_load_state("networkidle")
    page.get_by_role("button", name=re.compile("Add to Cart", re.I)).click()
    page.wait_for_timeout(800)


def go_to_cart_with_item(page: Page):
    clear_cart(page)
    add_product_to_cart(page)
    page.goto(CART_URL)
    page.wait_for_load_state("networkidle")
    dismiss_badge(page)


def place_valid_order(page: Page, tc: dict) -> str:
    checkout = CheckoutPage(page)
    checkout.navigate()
    checkout.fill_form(tc.get("name", ""), tc.get("address", ""), tc.get("phone", ""))
    checkout.select_cod()
    checkout.submit()
    page.wait_for_load_state("networkidle")
    expect(page).to_have_url(re.compile(r".*/order-confirmation"), timeout=15000)
    order_id_el = page.locator("text=/Order\\s*#?\\s*[A-Za-z0-9-]+/i").first
    if order_id_el.is_visible():
        return order_id_el.inner_text()
    return page.url


class TestAC1Navigation:
    @pytest.mark.parametrize("tc", get_cases_by_group("navigation"))
    def test_navigate_to_checkout(self, logged_in_page: Page, tc):
        tc_id = tc["tc_id"]
        page = logged_in_page
        go_to_cart_with_item(page)

        btn = page.get_by_text("Proceed to Checkout")
        expect(btn).to_be_visible()
        btn.click()
        page.wait_for_load_state("networkidle")

        expect(page).to_have_url(re.compile(r".*/checkout"))
        expect(page.get_by_text(re.compile("^Checkout$", re.I))).to_be_visible()
        print(f"[{tc_id}] PASSED")

    @pytest.mark.parametrize("tc", get_cases_by_group("empty_cart"))
    def test_checkout_hidden_when_empty(self, logged_in_page: Page, tc):
        tc_id = tc["tc_id"]
        page = logged_in_page
        clear_cart(page)
        page.goto(CART_URL)
        dismiss_badge(page)

        expect(page.get_by_text(tc["expected_message"])).to_be_visible()
        expect(page.get_by_text("Proceed to Checkout")).not_to_be_visible()
        print(f"[{tc_id}] PASSED")


class TestAC2OrderFlow:
    @pytest.mark.parametrize("tc", get_cases_by_group("success_order"))
    def test_successful_order(self, logged_in_page: Page, tc):
        tc_id = tc["tc_id"]
        page = logged_in_page
        go_to_cart_with_item(page)
        page.get_by_text("Proceed to Checkout").click()
        page.wait_for_load_state("networkidle")

        place_valid_order(page, tc)
        expect(page.get_by_text(re.compile("Order", re.I))).to_be_visible()
        print(f"[{tc_id}] PASSED")

    @pytest.mark.parametrize("tc", get_cases_by_group("back_confirmation"))
    def test_back_from_confirmation(self, logged_in_page: Page, tc):
        tc_id = tc["tc_id"]
        page = logged_in_page
        go_to_cart_with_item(page)
        page.get_by_text("Proceed to Checkout").click()
        place_valid_order(page, tc)

        page.go_back()
        page.wait_for_timeout(1500)
        url = page.url
        on_safe = (
            re.search(r"/(orders|home)?/?$", url)
            or "/login" in url
            or "order-confirmation" in url
        )
        empty_checkout = (
            "/checkout" in url
            and not CheckoutPage(page).name_field.input_value()
        )
        assert on_safe or not empty_checkout, (
            f"[{tc_id}] Back exposed empty checkout form at {url}"
        )
        print(f"[{tc_id}] PASSED")

    @pytest.mark.parametrize("tc", get_cases_by_group("double_click"))
    def test_double_click_place_order(self, logged_in_page: Page, tc):
        tc_id = tc["tc_id"]
        page = logged_in_page
        go_to_cart_with_item(page)
        page.get_by_text("Proceed to Checkout").click()

        checkout = CheckoutPage(page)
        checkout.fill_form(tc["name"], tc["address"], tc["phone"])
        checkout.select_cod()
        btn = checkout.place_order_btn
        btn.click()
        if btn.is_enabled():
            btn.click()
        page.wait_for_load_state("networkidle")
        expect(page).to_have_url(re.compile(r".*/order-confirmation"), timeout=15000)
        print(f"[{tc_id}] PASSED")


class TestAC3Validation:
    @pytest.fixture(autouse=True)
    def setup_cart(self, logged_in_page: Page):
        go_to_cart_with_item(logged_in_page)
        logged_in_page.get_by_text("Proceed to Checkout").click()
        logged_in_page.wait_for_load_state("networkidle")
        yield

    def _assert_stays_on_checkout(self, page: Page, tc_id: str):
        expect(page).to_have_url(re.compile(r".*/checkout"))
        print(f"[{tc_id}] remains on checkout")

    @pytest.mark.parametrize("tc", get_cases_by_group("validation"))
    def test_required_field_errors(self, logged_in_page: Page, tc):
        tc_id = tc["tc_id"]
        page = logged_in_page
        checkout = CheckoutPage(page)

        checkout.fill_form(tc.get("name", ""), tc.get("address", ""), tc.get("phone", ""))
        checkout.submit()

        group = tc["expected_result"]
        if group == "all_errors":
            for msg in (
                "Name is required",
                "Shipping Address is required",
                "Phone Number is required",
            ):
                expect(page.get_by_text(msg)).to_be_visible(timeout=5000)
        elif group == "name_error":
            expect(page.get_by_text("Name is required")).to_be_visible()
        elif group == "address_error":
            expect(page.get_by_text("Shipping Address is required")).to_be_visible()
        elif group == "phone_error":
            expect(page.get_by_text("Phone Number is required")).to_be_visible()
        elif group == "name_address_error":
            expect(page.get_by_text("Name is required")).to_be_visible()
            expect(page.get_by_text("Shipping Address is required")).to_be_visible()
        elif group == "name_phone_error":
            expect(page.get_by_text("Name is required")).to_be_visible()
            expect(page.get_by_text("Phone Number is required")).to_be_visible()
        elif group == "address_phone_error":
            expect(page.get_by_text("Shipping Address is required")).to_be_visible()
            expect(page.get_by_text("Phone Number is required")).to_be_visible()

        self._assert_stays_on_checkout(page, tc_id)

    @pytest.mark.parametrize("tc", get_cases_by_group("phone_invalid"))
    def test_invalid_phone(self, logged_in_page: Page, tc):
        tc_id = tc["tc_id"]
        page = logged_in_page
        checkout = CheckoutPage(page)
        checkout.fill_form(tc["name"], tc["address"], tc["phone"])
        checkout.select_cod()
        checkout.submit()

        expect(
            page.get_by_text(re.compile("Valid phone number required", re.I))
        ).to_be_visible(timeout=7000)
        self._assert_stays_on_checkout(page, tc_id)
        print(f"[{tc_id}] PASSED")

    @pytest.mark.parametrize("tc", get_cases_by_group("clear_name", "clear_phone", "clear_address"))
    def test_clear_error_on_resubmit(self, logged_in_page: Page, tc):
        tc_id = tc["tc_id"]
        page = logged_in_page
        checkout = CheckoutPage(page)
        group = tc["tc_group"]

        if group == "clear_name":
            checkout.fill_form("", tc["address"], tc["phone"])
            err = "Name is required"
            fix_name = "Nguyen Van A"
            checkout.submit()
            expect(page.get_by_text(err)).to_be_visible()
            checkout.name_field.fill(fix_name)
        elif group == "clear_phone":
            checkout.fill_form(tc["name"], tc["address"], "")
            err = "Phone Number is required"
            checkout.submit()
            expect(page.get_by_text(err)).to_be_visible()
            checkout.phone_field.fill(tc["phone"] or "0912345678")
        else:
            checkout.fill_form(tc["name"], "", tc["phone"])
            err = "Shipping Address is required"
            checkout.submit()
            expect(page.get_by_text(err)).to_be_visible()
            checkout.address_field.fill(
                tc["address"]
                or "123 Vo Van Tan, Phuong 6, Quan 3, Thanh pho Ho Chi Minh"
            )

        checkout.select_cod()
        checkout.submit()
        page.wait_for_load_state("networkidle")
        expect(page).to_have_url(re.compile(r".*/order-confirmation"), timeout=20000)
        print(f"[{tc_id}] PASSED")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
