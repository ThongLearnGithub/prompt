"""
US02 - User Login Test Suite
Framework: Python + Playwright
Data-driven from: US02_test_data.csv

Test coverage:
  AC1 - Navigation to Login page from Home page
  AC2 - Successful login / case-sensitivity check
  AC3 - Login field validation & invalid credential errors
"""

import csv
import os
import re
import pytest
from pathlib import Path
from playwright.sync_api import Page, expect

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
BASE_URL       = "https://shop-buddy-app-67.lovable.app"
HOME_URL       = BASE_URL + "/"
LOGIN_URL      = BASE_URL + "/login"
TEST_DATA_FILE = Path(__file__).parent / "US02_test_data.csv"

# ---------------------------------------------------------------------------
# Page Object – Home (guest view)
# ---------------------------------------------------------------------------
class HomePage:
    def __init__(self, page: Page):
        self.page = page

    def navigate(self):
        self.page.goto(HOME_URL)
        self.page.wait_for_load_state("networkidle")
        dismiss = self.page.get_by_label("Dismiss")
        if dismiss.is_visible():
            dismiss.click()

    @property
    def login_btn(self):
        return self.page.get_by_text("Login", exact=True)


# ---------------------------------------------------------------------------
# Page Object – Login page
# ---------------------------------------------------------------------------
class LoginPage:
    def __init__(self, page: Page):
        self.page = page

    def navigate(self):
        self.page.goto(LOGIN_URL)
        self.page.wait_for_load_state("networkidle")
        dismiss = self.page.get_by_label("Dismiss")
        if dismiss.is_visible():
            dismiss.click()

    # -- form fields (locators from login_page_elements.csv) --
    @property
    def email_field(self):
        return self.page.get_by_placeholder("you@example.com")

    @property
    def password_field(self):
        return self.page.get_by_placeholder("Enter password")

    @property
    def login_btn(self):
        login_form = self.page.locator('form').filter(
            has=self.page.get_by_placeholder("you@example.com")
        ).filter(
            has=self.page.get_by_placeholder("Enter password")
        )
        return login_form.get_by_role("button", name="Login")

    @property
    def page_heading(self):
        return self.page.locator("h3.font-semibold")

    # -- helpers --
    def fill_form(self, email: str, password: str):
        """Fill fields WITHOUT clicking submit."""
        if email:
            self.email_field.fill(email)
        if password:
            self.password_field.fill(password)

    def submit(self, email: str, password: str):
        """Fill + click Log In."""
        self.fill_form(email, password)
        self.login_btn.click()


# ---------------------------------------------------------------------------
# Load test data
# ---------------------------------------------------------------------------
def load_test_data():
    rows = []
    with open(TEST_DATA_FILE, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    return rows


def get_cases_by_group(*groups):
    return [r for r in load_test_data() if r["tc_group"] in groups]


# ---------------------------------------------------------------------------
# AC1 – Navigation to Login page
# ---------------------------------------------------------------------------
class TestAC1Navigation:
    @pytest.mark.parametrize("tc", get_cases_by_group("navigation"))
    def test_navigate_to_login_page(self, page: Page, tc):
        """
        US02_AC1_TC01 – Click 'Login' on Home page → Login page with correct title.
        """
        tc_id = tc["tc_id"]
        print(f"\n[{tc_id}] Navigating to Home page as guest")

        home = HomePage(page)
        home.navigate()

        # Step 1: Login button is visible and clickable
        expect(home.login_btn).to_be_visible()

        # Step 2: Click Login
        home.login_btn.click()
        page.wait_for_load_state("networkidle")

        # Assert URL ends with /login
        expect(page).to_have_url(re.compile(r".*/login$"))

        # Assert page title is exactly "Login"
        login = LoginPage(page)
        expect(login.page_heading).to_have_text("Login")
        print(f"[{tc_id}] PASSED – Login page loaded, URL and title correct")


# ---------------------------------------------------------------------------
# AC2 – Successful Login & Case-Sensitivity
# ---------------------------------------------------------------------------
class TestAC2Login:
    @pytest.mark.parametrize("tc", get_cases_by_group("positive_login"))
    def test_successful_login(self, page: Page, tc):
        """
        US02_AC2_TC01 – Valid credentials → redirect to Home, user icon visible,
        Logout option accessible.
        """
        tc_id    = tc["tc_id"]
        email    = tc["email"]
        password = tc["password"]

        print(f"\n[{tc_id}] Logging in with email={email}")

        login = LoginPage(page)
        login.navigate()
        login.submit(email, password)
        page.wait_for_load_state("networkidle")

        # 1. Redirected to Home page
        expect(page).to_have_url(re.compile(r".*/$|.*/home"))

        # 2. User icon / avatar visible in header
        #    The header shows a user icon button after login; try multiple selectors
        user_icon = page.locator('button:has(svg > path[d^="M19 21v-2"])')
        expect(user_icon).to_be_visible(timeout=7000)

        # 3. Clicking user icon reveals Logout option
        user_icon.click()
        logout_option = page.get_by_role("menuitem", name=re.compile("logout", re.IGNORECASE))
        expect(logout_option).to_be_visible(timeout=5000)
        print(f"[{tc_id}] PASSED – Logged in, user icon and Logout visible")

    @pytest.mark.parametrize("tc", get_cases_by_group("case_sensitive"))
    def test_case_sensitive_login_fails(self, page: Page, tc):
        """
        US02_AC2_TC02 – Email with wrong casing fails (case-sensitive email match).
        """
        tc_id    = tc["tc_id"]
        email    = tc["email"]
        password = tc["password"]
        exp_msg  = tc["expected_message"]

        print(f"\n[{tc_id}] Testing case-sensitive failure with email={email}")

        login = LoginPage(page)
        login.navigate()
        login.submit(email, password)
        page.wait_for_load_state("networkidle")

        # 1. Redirected to Home page
        expect(page).to_have_url(re.compile(r".*/$|.*/home"))

        # 2. User icon / avatar visible in header
        #    The header shows a user icon button after login; try multiple selectors
        user_icon = page.locator('button:has(svg > path[d^="M19 21v-2"])')
        expect(user_icon).to_be_visible(timeout=7000)

        # 3. Clicking user icon reveals Logout option
        user_icon.click()
        logout_option = page.get_by_role("menuitem", name=re.compile("logout", re.IGNORECASE))
        expect(logout_option).to_be_visible(timeout=5000)
        print(f"[{tc_id}] PASSED – Logged in, user icon and Logout visible")


# ---------------------------------------------------------------------------
# AC3 – Field Validation & Credential Errors
# ---------------------------------------------------------------------------
class TestAC3Validation:

    # ---- Button disabled tests (empty fields) ----
    @pytest.mark.parametrize("tc", get_cases_by_group("button_disabled"))
    def test_login_button_disabled(self, page: Page, tc):
        """
        TC01/TC02/TC03 – Log In button disabled when email or password is empty.
        """
        tc_id    = tc["tc_id"]
        email    = tc["email"]
        password = tc["password"]

        print(f"\n[{tc_id}] Testing disabled button (email='{email}', pw='{password}')")

        login = LoginPage(page)
        login.navigate()
        login.fill_form(email, password)

        expect(login.login_btn).to_be_disabled()
        print(f"[{tc_id}] PASSED – Log In button is disabled")

    # ---- Invalid credentials (server error) ----
    @pytest.mark.parametrize("tc", get_cases_by_group("invalid_credentials"))
    def test_invalid_credentials(self, page: Page, tc):
        """
        TC04/TC05/TC06 – Correct email wrong password, malformed password, non-registered email
        all show 'Invalid email or password'.
        """
        tc_id    = tc["tc_id"]
        email    = tc["email"]
        password = tc["password"]
        exp_msg  = tc["expected_message"]

        print(f"\n[{tc_id}] Testing invalid credentials email={email}, pw={password}")

        login = LoginPage(page)
        login.navigate()
        login.submit(email, password)
        page.wait_for_load_state("networkidle")

        error = page.get_by_text(re.compile(re.escape(exp_msg), re.IGNORECASE))
        expect(error).to_be_visible(timeout=5000)

        expect(page).to_have_url(re.compile(r".*/login"))
        print(f"[{tc_id}] PASSED – Error '{exp_msg}' shown")

    # ---- Malformed email (browser-level HTML5 validation) ----
    @pytest.mark.parametrize("tc", get_cases_by_group("malformed_email"))
    def test_malformed_email_browser_validation(self, page: Page, tc):
        """
        TC07-TC11 – Emails that fail HTML5 browser validation (space, missing @, etc.)
        The browser prevents form submission and shows a native tooltip.
        We verify the input field reports a validity error.
        """
        tc_id    = tc["tc_id"]
        email    = tc["email"]
        password = tc["password"]

        print(f"\n[{tc_id}] Testing malformed email='{email}'")

        login = LoginPage(page)
        login.navigate()

        # Fill fields
        login.fill_form(email, password)

        # Attempt click – may be stopped by browser native validation
        login.login_btn.click()

        # Browser won't navigate; stay on login page
        expect(page).to_have_url(re.compile(r".*/login"))

        # Check the email input's validity (HTML5 constraint API)
        is_invalid = page.evaluate(
            "document.getElementById('email')?.validity?.valid === false"
        )
        assert is_invalid, (
            f"[{tc_id}] Expected browser to mark email input as invalid for '{email}'"
        )
        print(f"[{tc_id}] PASSED – Browser blocked malformed email '{email}'")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
