import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urldefrag, urlsplit

from playwright.sync_api import Error, TimeoutError

from .axe import axe_metrics, audit_page
from .browser import DEFAULT_BROWSER, error_message, evaluate_result, open_page
from .readability import METHOD as READABILITY_METHOD, READABILITY_METRICS, readability


SNAPSHOT = "() => {\n" + Path(__file__).with_name("snapshot.js").read_text(encoding="utf-8") + "\n}"
METRIC_COLUMNS = ("readability_json", "axe_json", "navigation_json", "shadow_json")
SHADOW_FIELDS = ("roots", "visible_elements", "visible_words", "actionable_elements", "static_text_nodes")
STRUCTURAL_METRICS = ("max_dom_depth", "structural_density", "interactivity_ratio")
CHALLENGE_HEADER = "Cloudflare challenge (cf-mitigated: challenge)"
CHALLENGE_PAGE = "Challenge detected in page title or markup"
CONSENT_ACTIONS = {"cookie settings", "manage cookies", "accept all", "reject all",
                   "accept cookies", "reject cookies", "necessary only", "just necessary"}


@dataclass
class Capture:
    run_id: str
    requested_url: str
    captured_at: str
    wait_seconds: float
    timeout_seconds: float
    site_id: str | None = None
    depth: int | None = None
    parent_url: str | None = None
    browser_version: str | None = None
    status: str = "ok"
    error: str | None = None
    final_url: str | None = None
    http_status: int | None = None
    redirected: bool = False
    redirect_chain: str = "[]"
    title: str | None = None
    language: str | None = None
    consent_banner: bool | None = None
    missing_text: bool | None = None
    rendered_html: str | None = None
    main_text: str | None = None
    main_text_source: str | None = None
    main_word_count: int | None = None
    max_dom_depth: int | None = None
    visible_element_count: int | None = None
    visible_word_count: int | None = None
    actionable_element_count: int | None = None
    static_text_node_count: int | None = None
    screenshot: str | None = None
    readability_json: str | None = None
    axe_json: str | None = None
    navigation_json: str | None = None
    shadow_json: str | None = None

    @property
    def structural_density(self):
        if self.visible_word_count:
            return 100 * self.visible_element_count / self.visible_word_count
        return None

    @property
    def interactivity_ratio(self):
        if self.static_text_node_count:
            return self.actionable_element_count / self.static_text_node_count
        return None

    def analysis_metrics(self):
        text = json.loads(self.readability_json) if self.readability_json else {}
        audit = json.loads(self.axe_json) if self.axe_json else {}
        return {
            **{name: text.get(name) for name in READABILITY_METRICS}, **axe_metrics(audit),
            "readability_status": text.get("status"), "readability_method": text.get("method"),
            "readability_model": text.get("model"), "axe_status": audit.get("status"),
            "axe_version": audit.get("version"), "axe_ruleset": audit.get("ruleset"),
        }

    def shadow_metrics(self):
        # A legacy capture has no evidence about unvisited shadow trees.
        # Keep that distinct from measuring a page with zero open roots.
        data = json.loads(self.shadow_json) if self.shadow_json else {}
        return {f"shadow_{key}": data.get(key) for key in SHADOW_FIELDS}

    def summary(self):
        return {
            key: value for key, value in asdict(self).items()
            if key not in {"rendered_html", "main_text", *METRIC_COLUMNS}
        } | self.shadow_metrics() | self.analysis_metrics() | {
            "structural_density": self.structural_density, "interactivity_ratio": self.interactivity_ratio,
        }


def new_capture(run_id, url, wait, timeout, **site):
    return Capture(run_id, url, datetime.now(UTC).isoformat(), wait, timeout, **site)


def validate_url(url):
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username is not None:
        raise ValueError(f"Expected an HTTP(S) URL without credentials, got {url!r}")
    # Accessing port also validates its syntax and range.
    _ = parsed.port
    return urldefrag(url).url


def read_page(page, url, wait):
    documents = []

    def record_document(response):
        if response.request.is_navigation_request() and response.frame == page.main_frame:
            documents.append(response)

    page.on("response", record_document)
    try:
        initial_response = page.goto(url, wait_until="domcontentloaded")
        # The study measures the page at a fixed interval after DOMContentLoaded.
        page.wait_for_timeout(wait * 1000)
        snapshot = evaluate_result(page, SNAPSHOT)
    finally:
        page.remove_listener("response", record_document)
    response = documents[-1] if documents else initial_response
    redirects = [{"url": document.url, "status": document.status}
                 for document in documents if document.request.redirected_to is not None]
    return snapshot, response, redirects


def without_url_parameters(url):
    return urlsplit(url)._replace(query="", fragment="").geturl()


def has_accessible_consent_controls(page):
    # The accessibility tree can expose visible controls inside a closed shadow root.
    if page.context.browser.browser_type.name != "chromium":
        return False
    session = page.context.new_cdp_session(page)
    try:
        nodes = session.send("Accessibility.getFullAXTree")["nodes"]
    finally:
        session.detach()
    names = {
        node.get("name", {}).get("value", "").strip().casefold()
        for node in nodes if not node["ignored"] and node.get("role", {}).get("value") == "button"
    }
    return len(CONSENT_ACTIONS.intersection(names)) >= 2


def capture_page(page, capture, allowed_url=None, screenshot_path=None, *, include_analysis=True):
    browser = page.context.browser
    capture.browser_version = browser.version
    engine = {"firefox": "Firefox", "webkit": "WebKit"}.get(browser.browser_type.name)
    if engine:
        capture.browser_version = f"{engine} {browser.version}"
    try:
        snapshot, response, redirects = read_page(page, capture.requested_url, capture.wait_seconds)
        capture.final_url = snapshot["final_url"]
        header_challenge = False
        if response is not None:
            capture.http_status = response.status
            header_challenge = response.headers.get("cf-mitigated") == "challenge"
        capture.redirect_chain = json.dumps(redirects)
        capture.redirected = bool(redirects) or urldefrag(capture.final_url).url != capture.requested_url
        capture.title = snapshot["title"]
        capture.language = snapshot["language"]
        capture.consent_banner = snapshot["consent_banner"] or (
            snapshot["consent_host"] and has_accessible_consent_controls(page)
        )
        if allowed_url and not allowed_url(capture.final_url):
            capture.status = "out_of_scope"
            capture.final_url = without_url_parameters(capture.final_url)
            for redirect in redirects:
                redirect["url"] = without_url_parameters(redirect["url"])
            capture.redirect_chain = json.dumps(redirects)
            return []
        elif header_challenge or snapshot["challenge"]:
            capture.status = "blocked"
            capture.error = CHALLENGE_HEADER if header_challenge else CHALLENGE_PAGE
        elif capture.http_status in {401, 403, 429, 451}:
            capture.status = "blocked"
        elif capture.http_status is not None and capture.http_status >= 400:
            capture.status = "http_error"
        elif snapshot["content_type"] not in {"text/html", "application/xhtml+xml"}:
            capture.status = "non_html"
        elif snapshot["max_dom_depth"] is None:
            capture.status = "no_body"
        capture.rendered_html = snapshot["rendered_html"]
        if capture.status == "ok":
            for field in ("main_text", "main_text_source", "main_word_count", "max_dom_depth",
                          "visible_element_count", "visible_word_count", "actionable_element_count",
                          "static_text_node_count"):
                setattr(capture, field, snapshot[field])
            capture.missing_text = not bool(capture.main_text)
            capture.shadow_json = json.dumps(snapshot["shadow"])
    except TimeoutError as error:
        capture.status, capture.error = "timeout", error_message(error)
    except Error as error:
        capture.status, capture.error = "browser_error", error_message(error)
    else:
        if screenshot_path:
            screenshot_path.parent.mkdir(parents=True, exist_ok=True)
            try:
                page.screenshot(path=screenshot_path)
                capture.screenshot = str(screenshot_path)
            except Error as error:
                message = f"Screenshot unavailable. {error_message(error)}"
                capture.error = f"{capture.error}. {message}" if capture.error else message
        if capture.status == "ok":
            if include_analysis:
                capture.navigation_json = json.dumps(snapshot["navigation"], ensure_ascii=False)
                capture.axe_json = json.dumps(audit_page(page, capture.final_url), ensure_ascii=False)
                try:
                    result = readability(capture.main_text, capture.language, capture.main_word_count)
                except ImportError:
                    result = {"status": "unavailable", "method": READABILITY_METHOD,
                              "error": "Install the pinned Python requirements."}
                capture.readability_json = json.dumps(result)
            return snapshot["links"]
    return []


def capture_single_page(capture, *, browser_name=DEFAULT_BROWSER, include_analysis=True):
    try:
        with open_page(capture.timeout_seconds, browser_name) as page:
            capture_page(page, capture, include_analysis=include_analysis)
    except Error as error:
        capture.status, capture.error = "browser_error", error_message(error)
