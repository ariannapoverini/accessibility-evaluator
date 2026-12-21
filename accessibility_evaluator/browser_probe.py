"""Check one rendered page with Playwright and print its result as JSON."""

import argparse
import json
import math

from .browser import BROWSERS, DEFAULT_BROWSER
from .capture import CHALLENGE_HEADER, CHALLENGE_PAGE, capture_single_page, new_capture, validate_url


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--browser", choices=BROWSERS, default=DEFAULT_BROWSER,
                        help="Browser used for the probe (default: chrome).")
    parser.add_argument("--wait", type=float, default=3.0, help="Seconds after DOMContentLoaded (default: 3).")
    parser.add_argument("--timeout", type=float, default=20.0, help="Navigation and script timeout in seconds.")
    args = parser.parse_args()
    if not math.isfinite(args.wait) or args.wait < 0 or not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error("Wait must be finite and nonnegative, and timeout must be finite and positive.")
    try:
        url = validate_url(args.url)
    except ValueError as error:
        parser.error(str(error))

    capture = new_capture("probe", url, args.wait, args.timeout)
    capture_single_page(capture, browser_name=args.browser, include_analysis=False)
    result = {
        "framework": "playwright", "browser": args.browser, "started_at": capture.captured_at, "requested_url": url,
        "wait_seconds": args.wait, "timeout_seconds": args.timeout, "status": capture.status,
    }
    for key in ("final_url", "http_status", "title", "error", "main_word_count", "max_dom_depth",
                "visible_element_count", "visible_word_count", "actionable_element_count", "static_text_node_count"):
        if (value := getattr(capture, key)) is not None:
            result[key] = value
    if capture.browser_version:
        result["browser_version"] = capture.browser_version
        if args.browser == "chrome":
            result["chrome_version"] = capture.browser_version
    challenge_signals = {CHALLENGE_HEADER: "cf-mitigated header", CHALLENGE_PAGE: "page title or markup"}
    if capture.error in challenge_signals:
        result.update(status="challenge", challenge_signal=challenge_signals[capture.error])
    elif capture.status == "ok":
        if capture.http_status is None:
            result["status"] = "no_response"
        elif capture.missing_text:
            result["status"] = "missing_text"
        else:
            result["main_text_preview"] = capture.main_text[:240]
            result.update(capture.shadow_metrics())
    print(json.dumps(result, ensure_ascii=False), flush=True)
    return int(result["status"] != "ok")


if __name__ == "__main__":
    raise SystemExit(main())
