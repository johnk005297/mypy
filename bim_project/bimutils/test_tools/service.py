import typer
from playwright.sync_api import (
    Error as PlaywrightError,
    TimeoutError as PlaywrightTimeoutError,
    sync_playwright,
    Page
)

import re
import logging

_logger = logging.getLogger(__name__)


def select_auth_provider(page: Page, pattern: str = r"Local|Локальный") -> None:
    trigger = page.locator("pupa-select-trigger button")

    # Skip opening the dropdown if "Local" or "Локальный" is already selected
    if re.search(pattern, trigger.inner_text(), re.IGNORECASE):
        return

    # Otherwise, open the dropdown and click <pupa-option-text> inside the overlay
    trigger.click()
    page.locator(".cdk-overlay-container pupa-option-text") \
        .filter(has_text=re.compile(pattern, re.IGNORECASE)) \
        .first.click()

def check_login(url: str, username: str, password: str, interactive_mode: bool, provider: str, quiet: bool = True) -> None:
    """ Check login procedure in bimeister UI """

    url = url if url.startswith('http') else 'https://' + url
    with sync_playwright() as p:
        interactive_mode = False if interactive_mode else True
        browser = p.chromium.launch(headless=interactive_mode)
        page = browser.new_page()

        try:
            _logger.info(f"Opening login page: {url}")
            page.goto(url, timeout=15000)
            select_auth_provider(page, pattern=provider)

            page.locator("#username input").fill(username)
            page.locator("#password input").fill(password)
            with page.expect_response(lambda resp: "/auth" in resp.url and resp.request.method == "POST", timeout=10000) as response_info:
                page.get_by_role("button", name=re.compile(r"Sign in|Log in|Войти", re.IGNORECASE)).click()
                response = response_info.value
                _logger.info(f"Login API '{response.url}' returned HTTP {response.status}")
            if not response.ok:  # True for any HTTP 200–299 status code
                _logger.error(f"Login failed for '{username}': HTTP {response.status} - {response.text()}")
                raise typer.Exit(code=1)
            page.wait_for_url(lambda current_url: "/auth" not in current_url, timeout=7000)
            _logger.info(f"Login succeeded for '{username}' -> {page.url}")
        except PlaywrightTimeoutError as err:
            _logger.error(err)
            error_banner = page.locator("[role='alert'], .pupa-error, .error-message").first
            reason = error_banner.inner_text().strip() if error_banner.is_visible() else "Timed out waiting for redirect"
            _logger.error(f"Login failed for '{username}': {reason} ({err})")
            raise typer.Exit(code=1)
        except PlaywrightError as err:
            # Catches network errors (ERR_CONNECTION_REFUSED), crashed pages, or invalid selectors
            _logger.error(f"Playwright browser/network error during login for '{username}': {err}")
            raise typer.Exit(code=1)
        finally:
            # Always runs whether login succeeded or raised an error
            page.wait_for_timeout(1500)
            browser.close()


        # try:
        #     page.wait_for_url(lambda current_url: "/login" not in current_url, timeout=5000)
        #     _logger.info(f"Successfully logged in as '{username}' -> {page.url}")
        # except Exception:
        #     _logger.error(f"Login failed for user '{username}'. Check credentials or auth provider.")
        #     browser.close()
        #     raise typer.Exit(code=1)

