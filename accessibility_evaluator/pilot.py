import csv
import hashlib
import time
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import PurePosixPath
from urllib.parse import unquote, urldefrag, urlsplit

from playwright.sync_api import Error

from .browser import DEFAULT_BROWSER, error_message, open_page
from .capture import capture_page, new_capture, validate_url


EXCLUDED_PATH_PARTS = {
    "login", "log-in", "signin", "sign-in", "sso", "auth", "logout", "account", "minu", "checkout", "cart",
    "basket", "panier", "warenkorb", "winkelwagen", "search", "recherche", "zoeken",
}
EXCLUDED_SUFFIXES = {".pdf", ".doc", ".docx", ".zip", ".png", ".jpg", ".jpeg", ".svg", ".mp4"}
LAYER_CAPS = (1, 2, 2)


@dataclass(frozen=True)
class Site:
    site_id: str
    sector: str
    organisation: str
    market: str
    seed_url: str
    language: str
    scope_path: str
    selection_source: str
    tranco_rank: str

    def in_scope(self, url):
        target = urlsplit(url)
        seed = urlsplit(self.seed_url)
        path = unquote(target.path).rstrip("/")
        scope = self.scope_path.rstrip("/")
        return (target.scheme, target.netloc) == (seed.scheme, seed.netloc) and (
            path == scope or path.startswith(scope + "/")
        )

    def eligible_link(self, url):
        if not self.in_scope(url):
            return False
        target = urlsplit(url)
        path = PurePosixPath(unquote(target.path).lower())
        return not (target.query or EXCLUDED_PATH_PARTS.intersection(path.parts)
                    or path.suffix in EXCLUDED_SUFFIXES)


def load_sites(path):
    with path.open(newline="", encoding="utf-8") as registry:
        sites = [Site(**row) for row in csv.DictReader(registry)]
    if not sites or len({site.site_id for site in sites}) != len(sites):
        raise ValueError("Registry must contain at least one site and unique site IDs.")
    if len({site.seed_url for site in sites}) != len(sites):
        raise ValueError("Registry seed URLs must be unique.")
    for site in sites:
        if validate_url(site.seed_url) != site.seed_url or not site.scope_path.startswith("/") or not site.in_scope(site.seed_url):
            raise ValueError(f"Invalid seed URL or scope for {site.site_id}")
    return sites


def crawl_site(site, run_id, wait, timeout, screenshots=None, replay=None, *, max_pages=sum(LAYER_CAPS),
               browser_name=DEFAULT_BROWSER):
    layers = [{site.seed_url: None}, {}, {}]
    if replay is not None:
        layers = [{row["requested_url"]: row["parent_url"] for row in replay if row["depth"] == depth}
                  for depth in range(3)]
    seen = set()
    page = None
    last_navigation = 0.0
    total_attempted = 0
    with ExitStack() as browsers:
        for depth, layer in enumerate(layers):
            attempted = 0
            for url, parent in layer.items():
                if total_attempted >= max_pages:
                    return
                if attempted >= LAYER_CAPS[depth]:
                    break
                if replay is None and url in seen:
                    continue
                attempted += 1
                total_attempted += 1
                seen.add(url)
                capture = new_capture(run_id, url, wait, timeout, site_id=site.site_id, depth=depth, parent_url=parent)
                if not site.in_scope(url):
                    capture.status = "out_of_scope"
                    yield capture
                    continue
                if page is None:
                    try:
                        page = browsers.enter_context(open_page(timeout, browser_name))
                    except Error as error:
                        capture.status, capture.error = "browser_error", error_message(error)
                        yield capture
                        continue
                time.sleep(max(0, 1.0 - (time.monotonic() - last_navigation)))
                last_navigation = time.monotonic()
                screenshot = None
                if screenshots is not None:
                    name = hashlib.sha256(url.encode()).hexdigest()[:12]
                    screenshot = screenshots / f"{site.site_id}-{depth}-{name}.png"
                links = capture_page(page, capture, site.in_scope, screenshot)
                yield capture
                if capture.http_status == 429 or total_attempted >= max_pages:
                    return
                if capture.final_url:
                    seen.add(urldefrag(capture.final_url).url)
                if replay is None and depth < len(layers) - 1:
                    for link in links:
                        if site.eligible_link(link):
                            next_url = validate_url(link)
                            if next_url not in seen:
                                layers[depth + 1].setdefault(next_url, url)
