"""
US03 - User Logout Test Suite
Framework : Python + Playwright
No data-driven CSV (static credentials used throughout)

Test coverage:
  AC1 - Successful logout from authenticated session
  AC2 - Browser Back button cannot return user to authenticated pages after logout
        TC01 – My Orders page
        TC02 – Home page (authenticated state)
        TC03 – Product Detail page
        TC04 – Shopping Cart page
"""

import re
import pytest
from playwright.sync_api import Page, expect

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
BASE_URL   = "https://shop-buddy-app-67.lovable.app"
HOME_URL   = BASE_URL + "/"
LOGIN_URL  = BASE_URL + "/login"
ORDERS_URL = BASE_URL + "/orders"
CART_URL   = BASE_URL + "/cart"

# Static test credentials (no CSV needed for US03)
TEST_EMAIL    = "test.user@example.com"
TEST_PASSWORD = "P@ssword123"


# ---------------------------------------------------------------------------
# Page Objects
# ---------------------------------------------------------------------------
class LoginPage:
    def __init__(self, page: Page):
        self.page = page

    def navigate(self):
        self.page.goto(LOGIN_URL)
        self.page.wait_for_load_state("networkidle")
        self._dismiss_badge()

    def _dismiss_badge(self):
        dismiss = self.page.get_by_label("Dismiss")
        if dismiss.is_visible():
            dismiss.click()

    @property
    def email_field(self):
        return self.page.get_by_placeholder("you@example.com")

    @property
    def password_field(self):
        return self.page.get_by_placeholder("Enter password")

    @property
    def login_btn(self):
        login_form = self.page.locator("form").filter(
            has=self.page.get_by_placeholder("you@example.com")
        ).filter(
            has=self.page.get_by_placeholder("Enter password")
        )
        return login_form.get_by_role("button", name="Login")

    def login(self, email: str, password: str):
        self.navigate()
        self.email_field.fill(email)
        self.password_field.fill(password)
        self.login_btn.click()
        self.page.wait_for_load_state("networkidle")


class AuthHeader:
    """
    Page Object for the main site header.
    Contains locators for both authenticated and guest states.
    """
    def __init__(self, page: Page):
        # First, define a locator for the header itself.
        # The <header> tag has an implicit ARIA role of "banner".
        self.header_element = page.get_by_role("banner")
        self.page = page

        # --- Locators for AUTHENTICATED (Logged-In) State ---
        # Find the user icon specifically within the header
        self.user_icon = self.header_element.locator('button:has(svg > path[d^="M19 21v-2"])')
        
        # The logout item is not in the header, it appears in a dropdown menu
        self.logout_item = page.get_by_role("menuitem", name=re.compile("logout", re.IGNORECASE))

        # --- Locators for GUEST (Logged-Out) State ---
        # Find the Login and Sign Up buttons specifically within the header
        self.guest_login_btn = self.header_element.get_by_role("button", name="Login", exact=True)
        self.guest_signup_btn = self.header_element.get_by_role("button", name="Sign Up", exact=True)
    def logout(self):
        """Performs the full logout sequence and waits for navigation."""
        self.user_icon.click()
        expect(self.logout_item).to_be_visible()
        self.logout_item.click()
        self.page.wait_for_load_state("networkidle")

# ---------------------------------------------------------------------------
# Shared login fixture (function-scoped → fresh browser context each test)
# ---------------------------------------------------------------------------
@pytest.fixture()
def logged_in_page(page: Page) -> Page:
    """Log in with the test account and return the page at Home."""
    login = LoginPage(page)
    login.login(TEST_EMAIL, TEST_PASSWORD)
    # Confirm we are on the Home page before each test begins
    expect(page).to_have_url(re.compile(r".*/$|.*/home"))
    return page


# ---------------------------------------------------------------------------
# Helper – assert the page is in the unauthenticated state
# ---------------------------------------------------------------------------
def assert_unauthenticated(page: Page, tc_id: str):
    """
    After logout + back navigation, verify the session is still invalid:
      1. URL is /login  OR  page redirected back to /login
      2. Header shows Login + Sign Up (guest state), NOT the user icon
    """
    # Wait briefly for any redirect to settle
    page.wait_for_timeout(1500)

    current_url = page.url

    # If the app redirected us back to /login that's a pass
    on_login_page = "/login" in current_url

    # Check whether the authenticated user icon is present and visible
    user_icon = page.locator('button:has(svg > path[d^="M19 21v-2"])')
    user_icon_visible = user_icon.is_visible()

    assert on_login_page or not user_icon_visible, (
        f"[{tc_id}] Session appears still authenticated after logout. "
        f"URL='{current_url}', user_icon_visible={user_icon_visible}"
    )

    # If redirected to login, also verify the guest header buttons are shown
    if on_login_page:
        header = AuthHeader(page)
        expect(header.guest_login_btn).to_be_visible()
        expect(header.guest_signup_btn).to_be_visible()

    print(f"[{tc_id}] PASSED – Unauthenticated state confirmed after back navigation")


# ---------------------------------------------------------------------------
# AC1 – Successful Logout
# ---------------------------------------------------------------------------
class TestAC1SuccessfulLogout:

    def test_successful_logout(self, logged_in_page: Page):
        """
        US03_AC1_TC01
        Pre-condition : User is logged in; Home page; header shows user icon.
        Steps         : 1. Click user icon → dropdown with Logout appears.
                        2. Click Logout.
        Expectation   : Redirected to /login; header switches to Login + Sign Up.
        """
        tc_id  = "US03_AC1_TC01_SuccessfulLogout"
        page   = logged_in_page
        header = AuthHeader(page)

        print(f"\n[{tc_id}] Starting – user should be logged in on Home page")

        # Step 1: User icon is visible
        expect(header.user_icon).to_be_visible(timeout=7000)

        # Step 1: Click user icon → dropdown appears with Logout option
        header.user_icon.click()
        expect(header.logout_item).to_be_visible(timeout=5000)
        print(f"[{tc_id}] Dropdown visible with Logout option")

        # Step 2: Click Logout
        header.logout_item.click()
        page.wait_for_load_state("networkidle")

        # Expectation 1: Redirected to /login
        expect(page).to_have_url(re.compile(r".*/login"))
        print(f"[{tc_id}] Redirected to /login")

        # Expectation 2: Header shows guest state
        expect(header.guest_login_btn).to_be_visible()
        expect(header.guest_signup_btn).to_be_visible()
        print(f"[{tc_id}] PASSED – Header shows Login + Sign Up (guest state)")


# ---------------------------------------------------------------------------
# AC2 – Back button cannot restore authenticated session after logout
# ---------------------------------------------------------------------------
class TestAC2AuthenticatedPageLock:
    def test_orders_page_lock(self, logged_in_page: Page):
        """
        US03_AC2_TC01
        Pre-condition : User logged in → navigate to My Orders → logout.
        Step          : Press browser Back.
        Expectation   : My Orders NOT displayed; user on or redirected to /login.
        """
        tc_id  = "US03_AC2_TC01_AuthenticatedPageLock"
        page   = logged_in_page
        header = AuthHeader(page)

        print(f"\n[{tc_id}] Navigating to My Orders page before logout")

        # Pre-condition: navigate to My Orders while authenticated
        page.goto(ORDERS_URL)
        page.wait_for_load_state("networkidle")
        print(f"[{tc_id}] On My Orders page: {page.url}")

        # Logout
        header.logout()
        expect(page).to_have_url(re.compile(r".*/login"))
        print(f"[{tc_id}] Logged out, on /login")

        # Step: press browser Back
        page.go_back()
        assert_unauthenticated(page, tc_id)
    def test_home_page_lock(self, logged_in_page: Page):
        """
        US03_AC2_TC02
        Pre-condition : User logged in on Home page → logout.
        Step          : Press browser Back.
        Expectation   : Authenticated Home page NOT displayed; user on /login.
        """
        tc_id  = "US03_AC2_TC02_PublicPageLock"
        page   = logged_in_page
        header = AuthHeader(page)

        print(f"\n[{tc_id}] Confirming logged-in state on Home page")

        # Pre-condition: already on Home (fixture lands here)
        expect(header.user_icon).to_be_visible(timeout=7000)

        # Logout
        header.logout()
        expect(page).to_have_url(re.compile(r".*/login"))
        print(f"[{tc_id}] Logged out, on /login")

        # Step: press browser Back
        page.go_back()
        assert_unauthenticated(page, tc_id)

    def test_product_page_lock(self, logged_in_page: Page):
        """
        US03_AC2_TC03
        Pre-condition : User logged in → navigate to a Product Detail page → logout.
        Step          : Press browser Back.
        Expectation   : Product page NOT displayed in authenticated state; user on /login.
        """
        tc_id  = "US03_AC2_TC03_ProductPageLock"
        page   = logged_in_page
        header = AuthHeader(page)

        print(f"\n[{tc_id}] Finding a product link on Home page")

        # Navigate to the first product detail page found on Home
        page.goto(HOME_URL)
        page.wait_for_load_state("networkidle")

        # Click the first product card / link
        product_link = page.locator("a[href*='/product']").first
        expect(product_link).to_be_visible(timeout=7000)
        product_link.click()
        page.wait_for_load_state("networkidle")
        product_url = page.url
        print(f"[{tc_id}] On Product page: {product_url}")

        # Logout (user icon must still be in header on product page)
        header.logout()
        expect(page).to_have_url(re.compile(r".*/login"))
        print(f"[{tc_id}] Logged out, on /login")

        # Step: press browser Back
        page.go_back()
        assert_unauthenticated(page, tc_id)

    def test_cart_page_lock(self, logged_in_page: Page):
        """
        US03_AC2_TC04
        Pre-condition : User logged in, at least one item in cart → navigate to Cart → logout.
        Step          : Press browser Back.
        Expectation   : Cart NOT displayed with authenticated contents;
                        user sees 'Please login to view your cart.' or is on /login.
        """
        tc_id  = "US03_AC2_TC04_CartPageLock"
        page   = logged_in_page
        header = AuthHeader(page)

        print(f"\n[{tc_id}] Adding an item to cart then navigating to Cart page")

        # Add one item to the cart from Home
        page.goto(HOME_URL)
        page.wait_for_load_state("networkidle")

        add_to_cart_btn = page.get_by_role(
            "button", name=re.compile(r"^Add$", re.IGNORECASE)
        ).first
        expect(add_to_cart_btn).to_be_visible(timeout=7000)
        add_to_cart_btn.click()
        page.wait_for_timeout(1000)  # allow cart update

        # Navigate to Cart
        page.goto(CART_URL)
        page.wait_for_load_state("networkidle")
        print(f"[{tc_id}] On Cart page: {page.url}")

        # Logout
        header.logout()
        expect(page).to_have_url(re.compile(r".*/login"))
        print(f"[{tc_id}] Logged out, on /login")

        # Step: press browser Back
        page.go_back()
        page.wait_for_timeout(1500)

        current_url = page.url
        page_source = page.content()

        # Expectation: either redirected back to /login OR cart shows the
        # unauthenticated placeholder message
        on_login_page = "/login" in current_url
        shows_guest_cart_msg = "Please login to view your cart" in page_source

        assert on_login_page or shows_guest_cart_msg, (
            f"[{tc_id}] Expected /login redirect or guest cart message. "
            f"URL='{current_url}'"
        )

        if on_login_page:
            auth_header = AuthHeader(page)
            expect(auth_header.guest_login_btn).to_be_visible()
            expect(auth_header.guest_signup_btn).to_be_visible()

        print(
            f"[{tc_id}] PASSED – Cart locked after logout "
            f"(on_login={on_login_page}, guest_msg={shows_guest_cart_msg})"
        )

# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
