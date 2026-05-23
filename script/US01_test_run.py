"""
US01 - User Registration Test Suite
Framework: Python + Playwright
Data-driven from: US01_test_data.csv

Test coverage:
  AC1 - Navigation to Registration page
  AC2 - Successful registration (valid data)
  AC3 - Email validation errors
  AC4 - Password validation errors
  AC5 - Duplicate email handling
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
REGISTER_URL   = BASE_URL + "/register"
LOGIN_URL      = BASE_URL + "/login"
TEST_DATA_FILE = Path(__file__).parent / "US01_test_data.csv"

# ---------------------------------------------------------------------------
# Helpers – Locators (derived from register_page_elements.csv)
# ---------------------------------------------------------------------------
class RegisterPage:
    def __init__(self, page: Page):
        self.page = page
        self.URL = f"{BASE_URL}/register"
        
        # --- ADD THIS LINE ---
        self.email_input = self.page.get_by_label("Email")
        # ---------------------
        
        self.password_input = self.page.get_by_placeholder("8-20 characters")
        self.confirm_input = self.page.get_by_placeholder("Re-enter password")

    def navigate(self):
        self.page.goto(REGISTER_URL)
        self.page.wait_for_load_state("networkidle")

    # -- header nav --
    @property
    def sign_up_btn(self):
        return self.page.get_by_text("Sign Up", exact=True)

    @property
    def login_nav_btn(self):
        return self.page.get_by_text("Login", exact=True)

    # -- form fields --
    @property
    def email_field(self):
        return self.page.get_by_placeholder("you@example.com")

    @property
    def password_field(self):
        return self.page.get_by_placeholder("8-20 characters")

    @property
    def confirm_password_field(self):
        return self.page.get_by_placeholder("Re-enter password")

    @property
    def register_btn(self):
        return self.page.get_by_text("Register", exact=True)

    # -- page heading --
    @property
    def page_heading(self):
        return self.page.locator("h3.font-semibold")

    def fill_and_submit(self, email: str, password: str, confirm: str):
        if email:
            self.email_field.fill(email)
        if password:
            self.password_field.fill(password)
        if confirm:
            self.confirm_password_field.fill(confirm)
        self.register_btn.click()

    def fill_form(self, email: str, password: str, confirm: str):
        """Fill form WITHOUT clicking Register."""
        if email:
            self.email_field.fill(email)
        if password:
            self.password_field.fill(password)
        if confirm:
            self.confirm_password_field.fill(confirm)


class LoginPage:
    def __init__(self, page: Page):
        self.page = page

    def navigate(self):
        self.page.goto(LOGIN_URL)
        self.page.wait_for_load_state("networkidle")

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

    def login(self, email: str, password: str):
        self.email_field.fill(email)
        self.password_field.fill(password)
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
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture(scope="function")
def page_with_dismissed_badge(page: Page):
    """Navigate to home and dismiss the Lovable badge if present."""
    page.goto(HOME_URL)
    page.wait_for_load_state("networkidle")
    dismiss = page.get_by_label("Dismiss")
    if dismiss.is_visible():
        dismiss.click()
    return page


# ---------------------------------------------------------------------------
# AC1 – Navigation to Registration page
# ---------------------------------------------------------------------------
class TestAC1Navigation:
    @pytest.mark.parametrize("tc", get_cases_by_group("navigation"))
    def test_navigate_to_register_page(self, page: Page, tc):
        """
        US01_AC1_TC01 – Click 'Sign Up' on home page → Registration page loaded.
        """
        tc_id = tc["tc_id"]
        print(f"\n[{tc_id}] Navigating to Home page")

        # Step 1: Navigate to Home page
        page.goto(HOME_URL)
        page.wait_for_load_state("networkidle")

        # Dismiss badge if present
        dismiss = page.get_by_label("Dismiss")
        if dismiss.is_visible():
            dismiss.click()

        # Step 2: Sign Up button is visible
        sign_up = page.get_by_text("Sign Up", exact=True)
        expect(sign_up).to_be_visible()

        # Step 3: Click Sign Up
        sign_up.click()
        page.wait_for_load_state("networkidle")

        # Verify redirect and page title
        expect(page).to_have_url(re.compile(r".*/register"))
        expect(page.locator("h3.font-semibold")).to_have_text("Create an Account")
        print(f"[{tc_id}] PASSED – Registration page loaded with correct heading")


# ---------------------------------------------------------------------------
# AC2 – Successful Registration
# ---------------------------------------------------------------------------
class TestAC2SuccessfulRegistration:
    @pytest.mark.parametrize("tc", get_cases_by_group("positive_reg"))
    def test_successful_registration(self, page: Page, tc):
        """
        Registers with valid credentials and optionally verifies login works.
        """
        tc_id      = tc["tc_id"]
        email      = tc["email"]
        password   = tc["password"]
        confirm    = tc["confirm_password"]
        exp_msg    = tc["expected_message"]
        do_login   = tc["check_login_after"].strip().lower() == "yes"

        print(f"\n[{tc_id}] Registering with email={email}")

        reg = RegisterPage(page)
        reg.navigate()

        # Dismiss badge
        dismiss = page.get_by_label("Dismiss")
        if dismiss.is_visible():
            dismiss.click()

        expect(page.get_by_role("button", name="Sign Up")).to_be_visible()
        expect(page.get_by_role("button", name="Login")).to_be_visible()
        

        reg.fill_and_submit(email, password, confirm)
        page.wait_for_load_state("networkidle")

        

        # Assert success message (partial match for flexibility)
        success_locator = page.get_by_text(exp_msg)
        expect(success_locator).to_be_visible(timeout=7000)

        # Assert redirect to login page
        expect(page).to_have_url(re.compile(r".*/login"))

        expect(page.get_by_role("button", name="Sign Up")).to_be_visible()
        expect(page.get_by_role("button", name="Login")).to_be_visible()
        
        
        
        print(f"[{tc_id}] Registration succeeded, redirected to login")

        if do_login:
            login = LoginPage(page)
            login.email_field.fill(email)
            login.password_field.fill(password)
            login.login_btn.click()
            page.wait_for_load_state("networkidle")

            # After login → Home page
            expect(page).to_have_url(re.compile(r".*/$|.*/home"))
            print(f"[{tc_id}] Login after registration confirmed")


# ---------------------------------------------------------------------------
# AC3 – Email Validation
# ---------------------------------------------------------------------------
class TestAC3EmailValidation:
    @pytest.mark.parametrize("tc", get_cases_by_group("invalid_email"))
    def test_email_validation(self, page: Page, tc):
        """
        Covers empty email (button disabled) and malformed email (error message).
        """
        tc_id     = tc["tc_id"]
        email     = tc["email"]
        password  = tc["password"]
        confirm   = tc["confirm_password"]
        result    = tc["expected_result"]
        exp_msg   = tc["expected_message"]

        print(f"\n[{tc_id}] Testing email='{email}'")

        reg = RegisterPage(page)
        reg.navigate()

        dismiss = page.get_by_label("Dismiss")
        if dismiss.is_visible():
            dismiss.click()

        if result == "button_disabled":
            # Fill only password & confirm; leave email empty
            reg.fill_form(email, password, confirm)
            # Register button should be disabled
            expect(reg.register_btn).to_be_disabled()
            print(f"[{tc_id}] PASSED – Register button disabled for empty email")

        elif result == "email_error":
            reg.fill_form(email, password, confirm)

            validation_message = reg.email_input.evaluate(
                "el => el.validationMessage"
            )

            assert validation_message == exp_msg
            print(f"[{tc_id}] PASSED – Error '{exp_msg}' displayed")


# ---------------------------------------------------------------------------
# AC4 – Password Validation
# ---------------------------------------------------------------------------
class TestAC4PasswordValidation:
    @pytest.mark.parametrize("tc", get_cases_by_group("invalid_password"))
    def test_password_validation(self, page: Page, tc):
        """
        Covers empty password/confirm (button disabled) and rule violations (error messages).
        """
        tc_id    = tc["tc_id"]
        email    = tc["email"]
        password = tc["password"]
        confirm  = tc["confirm_password"]
        result   = tc["expected_result"]
        exp_msg  = tc["expected_message"]

        print(f"\n[{tc_id}] Testing password='{password}', confirm='{confirm}'")

        reg = RegisterPage(page)
        reg.navigate()

        dismiss = page.get_by_label("Dismiss")
        if dismiss.is_visible():
            dismiss.click()

        if result == "button_disabled":
            reg.fill_form(email, password, confirm)
            expect(reg.register_btn).to_be_disabled()
            print(f"[{tc_id}] PASSED – Register button disabled")

        elif result == "password_error":
            reg.fill_form(email, password, confirm)

            reg.register_btn.click()

            error = page.get_by_text(exp_msg)
            expect(error).to_be_visible(timeout=5000)

            # Assert that the retrieved message is correct
            
            print(f"[{tc_id}] PASSED – Validation message is correct.")


# ---------------------------------------------------------------------------
# AC5 – Duplicate Email
# ---------------------------------------------------------------------------
class TestAC5DuplicateEmail:
    @pytest.mark.parametrize("tc", get_cases_by_group("duplicate_email"))
    def test_duplicate_email(self, page: Page, tc):
        """
        Attempts to register with an email that already exists.
        Exact duplicate and case-insensitive duplicate.
        """
        tc_id    = tc["tc_id"]
        email    = tc["email"]
        password = tc["password"]
        confirm  = tc["confirm_password"]
        exp_msg  = tc["expected_message"]

        print(f"\n[{tc_id}] Testing duplicate email='{email}'")

        reg = RegisterPage(page)
        reg.navigate()

        dismiss = page.get_by_label("Dismiss")
        if dismiss.is_visible():
            dismiss.click()

        reg.fill_and_submit(email, password, confirm)
        page.wait_for_load_state("networkidle")

        error = page.get_by_text(exp_msg)

        # Assert that the error message is visible on the page
        expect(error).to_be_visible()


        # User stays on Register page
        expect(page).to_have_url(re.compile(r".*/register"))
        print(f"[{tc_id}] PASSED – Duplicate email error shown")


# ---------------------------------------------------------------------------
# Entry point (optional: run directly)
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
