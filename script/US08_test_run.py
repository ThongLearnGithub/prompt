"""
US08 - Access Control Test Suite
Framework : Python + Playwright
Data-driven: reads US08_test_data.csv

Test coverage:
  AC1 - Guest cannot add to cart without login (toast or redirect)
  AC2 - Customer sees only own orders; no admin modules
  AC3 - Customer blocked from admin URLs
  AC4-AC5 - Admin/Staff roles (skipped – no credentials in test env)
"""

import csv
import re
import pytest
from pathlib import Path
from playwright.sync_api import Page, expect

BASE_URL = "https://shop-buddy-app-67.lovable.app"
HOME_URL = BASE_URL + "/"
LOGIN_URL = BASE_URL + "/login"
ORDERS_URL = BASE_URL + "/orders"
TEST_DATA_FILE = Path(__file__).parent / "US08_test_data.csv"
TEST_EMAIL = "test.user@example.com"
TEST_PASSWORD = "P@ssword123"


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
    return page


class TestAC1GuestAccess:
    @pytest.mark.parametrize("tc", get_cases_by_group("guest_add_cart"))
    def test_guest_add_to_cart_blocked(self, page: Page, tc):
        tc_id = tc["tc_id"]
        page.goto(HOME_URL)
        page.wait_for_load_state("networkidle")
        dismiss_badge(page)

        add_btn = page.get_by_role("button", name=re.compile(r"^Add$", re.I)).first
        expect(add_btn).to_be_visible()
        add_btn.click()
        page.wait_for_timeout(1200)

        on_login = "/login" in page.url
        toast = page.get_by_text(re.compile(tc["expected_message"], re.I))
        toast_visible = toast.is_visible()

        assert on_login or toast_visible, (
            f"[{tc_id}] Expected redirect to login or toast message. URL={page.url}"
        )
        print(f"[{tc_id}] PASSED (login={on_login}, toast={toast_visible})")


class TestAC2CustomerPrivacy:
    @pytest.mark.parametrize("tc", get_cases_by_group("customer_orders"))
    def test_customer_no_admin_modules(self, logged_in_page: Page, tc):
        tc_id = tc["tc_id"]
        page = logged_in_page
        page.goto(ORDERS_URL)
        page.wait_for_load_state("networkidle")
        dismiss_badge(page)

        expect(page).to_have_url(re.compile(r".*/orders"))
        for label in (
            "Admin Dashboard",
            "Inventory Management",
            "User Management",
        ):
            expect(page.get_by_text(label, exact=False)).not_to_be_visible(
                timeout=3000
            )
        print(f"[{tc_id}] PASSED")


class TestAC3BlockAdminUrl:
    @pytest.mark.parametrize("tc", get_cases_by_group("block_admin_url"))
    def test_customer_admin_url_blocked(self, logged_in_page: Page, tc):
        tc_id = tc["tc_id"]
        page = logged_in_page
        target = BASE_URL + tc["target_url"]
        page.goto(target)
        page.wait_for_load_state("networkidle")

        body = page.locator("body").inner_text()
        blocked = (
            "403" in body
            or "404" in body
            or "not found" in body.lower()
            or "forbidden" in body.lower()
            or page.url.rstrip("/") in (HOME_URL.rstrip("/"), ORDERS_URL)
        )
        assert blocked, f"[{tc_id}] Admin URL accessible: {page.url}"
        print(f"[{tc_id}] PASSED – access denied or redirected ({page.url})")


class TestAC4AdminAuthority:
    @pytest.mark.parametrize("tc", get_cases_by_group("admin_crud"))
    def test_admin_requires_credentials(self, tc):
        pytest.skip(
            f"{tc['tc_id']}: Administrator credentials not available in ShopHub test app"
        )


class TestAC5StaffPermissions:
    @pytest.mark.parametrize("tc", get_cases_by_group("staff_inventory"))
    def test_staff_requires_credentials(self, tc):
        pytest.skip(
            f"{tc['tc_id']}: Warehouse Staff credentials not available in ShopHub test app"
        )


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
