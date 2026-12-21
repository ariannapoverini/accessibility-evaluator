import os
from contextlib import contextmanager

from playwright.sync_api import sync_playwright


CRAWLER_AGENT = "AccessibilityEvaluator"
BROWSER_LANGUAGES = "en-GB,en"
DEFAULT_BROWSER = "chrome"
BROWSERS = (DEFAULT_BROWSER, "firefox", "webkit")


@contextmanager
def open_page(timeout, browser_name=DEFAULT_BROWSER):
    with sync_playwright() as playwright:
        if browser_name == "chrome":
            browser = playwright.chromium.launch(channel="chrome", executable_path=os.environ.get("CHROME_BINARY"))
        elif browser_name in {"firefox", "webkit"}:
            browser = getattr(playwright, browser_name).launch()
        else:
            raise ValueError(f"Unknown browser {browser_name!r}.")
        try:
            options = {}
            if browser_name != "chrome":
                # Read the browser's own identifier before adding the evaluator's marker.
                blank = browser.new_page()
                try:
                    agent = blank.evaluate("navigator.userAgent")
                    options["user_agent"] = f"{agent} {CRAWLER_AGENT}/0.1"
                finally:
                    blank.close()
            context = browser.new_context(
                viewport={"width": 1365, "height": 900}, device_scale_factor=1, locale="en-GB",
                accept_downloads=False, **options,
            )
            try:
                page = context.new_page()
                page.set_default_timeout(timeout * 1000)
                if browser_name == "chrome":
                    agent = page.evaluate("navigator.userAgent")
                    context.new_cdp_session(page).send("Network.setUserAgentOverride", {
                        "userAgent": f"{agent} {CRAWLER_AGENT}/0.1", "acceptLanguage": BROWSER_LANGUAGES,
                    })
                yield page
            finally:
                context.close()
        finally:
            browser.close()


def evaluate_result(page, expression, arg=None):
    """Read a result object using the page's script timeout."""
    handle = page.wait_for_function(expression, arg=arg)
    try:
        return handle.json_value()
    finally:
        handle.dispose()


def error_message(error):
    return (error.message or type(error).__name__).split("\n", 1)[0]
