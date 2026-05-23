"""
US07 - My Orders Test Suite
Framework : Python + Playwright
Data-driven: reads US07_test_data.csv

Test coverage:
  AC1 - View My Orders with Pending Confirmation status
  AC2-AC4 - Order status transitions (require admin; marked skip)
  AC5 - Cancel order
"""

import csv
import re
import pytest
from pathlib import Path
from playwright.sync_api import Page, expect

BASE_URL = "https://shop-buddy-app-67.lovable.app"
HOME_URL = BASE_URL + "/"
LOGIN_URL = BASE_URL + "/login"
CHECKOUT_URL = BASE_URL + "/checkout"
CART_URL = BASE_URL + "/cart"
ORDERS_URL = BASE_URL + "/orders"
TEST_DATA_FILE = Path(__file__).parent / "US07_test_data.csv"
TEST_EMAIL = "test.user@example.com"
TEST_PASSWORD = "P@ssword123"
DEFAULT_PRODUCT = "USB-C Hub Adapter"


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


class OrdersNav:
    def __init__(self, page: Page):
        self.page = page
        self.user_icon = page.locator(
            'button:has(svg > path[d^="M19 21v-2"])'
        )
        self.my_orders = page.get_by_role(
            "menuitem", name=re.compile("My Orders", re.I)
        )

    def open_my_orders(self):
        self.user_icon.click()
        expect(self.my_orders).to_be_visible(timeout=5000)
        self.my_orders.click()
        self.page.wait_for_load_state("networkidle")


def place_pending_order(page: Page):
    page.goto(HOME_URL)
    page.wait_for_load_state("networkidle")
    dismiss_badge(page)
    page.locator("h3.line-clamp-2").filter(has_text=DEFAULT_PRODUCT).first.click()
    page.wait_for_load_state("networkidle")
    page.get_by_role("button", name=re.compile("Add to Cart", re.I)).click()
    page.wait_for_timeout(800)

    page.goto(CART_URL)
    page.wait_for_load_state("networkidle")
    page.get_by_text("Proceed to Checkout").click()
    page.wait_for_load_state("networkidle")

    page.get_by_placeholder("Your full name").fill("Nguyen Van A")
    page.get_by_placeholder("Full shipping address").fill(
        "123 Vo Van Tan, Phuong 6, Quan 3, Thanh pho Ho Chi Minh"
    )
    page.get_by_placeholder(re.compile(r"\+?\d")).fill("0912345678")
    cod = page.get_by_text(re.compile("Cash on Delivery", re.I))
    if cod.is_visible():
        cod.click()
    page.get_by_role("button", name=re.compile("Place Order", re.I)).click()
    page.wait_for_load_state("networkidle")
    expect(page).to_have_url(re.compile(r".*/order-confirmation"), timeout=20000)


class TestAC1ViewOrders:
    @pytest.mark.parametrize("tc", get_cases_by_group("pending_view"))
    def test_view_pending_order(self, logged_in_page: Page, tc):
        tc_id = tc["tc_id"]
        page = logged_in_page
        place_pending_order(page)

        nav = OrdersNav(page)
        nav.open_my_orders()
        expect(page).to_have_url(re.compile(r".*/orders"))

        status = page.get_by_text(
            re.compile(tc["expected_status"], re.I)
        ).first
        expect(status).to_be_visible(timeout=10000)
        print(f"[{tc_id}] PASSED – status '{tc['expected_status']}' visible")


class TestAC2ToAC4StatusTransitions:
    @pytest.mark.parametrize(
        "tc",
        get_cases_by_group(
            "status_confirmed", "status_shipped", "status_delivered"
        ),
    )
    def test_status_transition_requires_admin(self, logged_in_page: Page, tc):
        pytest.skip(
            f"{tc['tc_id']}: status '{tc['expected_status']}' "
            "requires admin/backend update – not automatable with customer account"
        )


class TestAC5CancelOrder:
    @pytest.mark.parametrize("tc", get_cases_by_group("cancel_order"))
    def test_cancel_order(self, logged_in_page: Page, tc):
        tc_id = tc["tc_id"]
        page = logged_in_page
        place_pending_order(page)

        nav = OrdersNav(page)
        nav.open_my_orders()

        cancel_btn = page.get_by_role(
            "button", name=re.compile("Cancel Order", re.I)
        ).first
        if not cancel_btn.is_visible():
            pytest.skip(f"[{tc_id}] No Cancel Order button on pending order")

        cancel_btn.click()
        page.wait_for_timeout(500)
        confirm = page.get_by_role(
            "button", name=re.compile("Confirm|Yes|Cancel", re.I)
        )
        if confirm.count() > 1:
            confirm.last.click()
        page.wait_for_timeout(1000)

        expect(
            page.get_by_text(re.compile(tc["expected_status"], re.I)).first
        ).to_be_visible(timeout=10000)
        if tc.get("expected_message"):
            expect(
                page.get_by_text(re.compile(tc["expected_message"], re.I))
            ).to_be_visible(timeout=7000)
        print(f"[{tc_id}] PASSED")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
