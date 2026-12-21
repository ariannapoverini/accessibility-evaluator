"""Extend a saved page index to ten distinct public pages per website."""

import argparse
import csv
import hashlib
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import ExitStack
from dataclasses import replace
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urljoin, urlsplit

from playwright.sync_api import Error
from protego import Protego

from .browser import CRAWLER_AGENT, error_message, open_page
from .capture import Capture, capture_page, new_capture, validate_url, without_url_parameters
from .inventory import inventory, read_only
from .report import read_screenshot
from .storage import open_db, save


GOAL = 10
EXCLUDE = re.compile(
    r"(?:^|[/_.-])(?:saml|logon|logoff|register|signup|connexion|signout|myaccount|wishlist|orders?"
    r"|payment|password|delete|remove|unsubscribe|subscribe|add-to-cart|addtocart|submissions|oauth|redirect"
    r"|cancel|history|create|mycd|personal|user|users|registreren|signup|password-reset"
    r"|download|admin|session|api|inloggen|anmelden|abmelden|accedi|vhod)(?:$|[/_.-])"
    r"|\.(?:xlsx?|pptx?|docx?|rtf|odt|jpe?g|gif|webp|mp3|mov|xml|json|ics|csv|gz|rar|exe|dmg)$"
)
TRACKING = {"ref", "ref_", "tag", "utm_campaign", "utm_source", "utm_medium", "utm_content", "utm_term"}
PUBLIC_INFO = re.compile(r"/(?:loja-online|servicos|contactos|help|about|services|contact|faq|support|info|customer-service"
                         r"|chi-siamo|assistenza-clienti|servizi-aggiuntivi)(?:/|$)", re.I)
CHALLENGE = re.compile(r"^(?:let.s confirm you are human|access blocked|access denied|request rejected|"
                       r"please verify you are a human|just a moment|robot check|captcha|security verification)\b", re.I)


def page_key(url):
    parsed = urlsplit(url)
    # The Madrid portal uses a content identifier to select a service page.
    content = dict(parse_qsl(parsed.query)).get("vgnextoid") if parsed.hostname == "sede.madrid.es" else None
    return (parsed.hostname, unquote(parsed.path).rstrip("/"), content)


def text_key(capture):
    return " ".join((capture.main_text or "").casefold().split())


def canonical_key(c):
    # Some sites set a site-wide canonical even on distinct pages. Also require matching titles.
    if not c.title:
        return None
    tag = re.search(r"""<link\b[^>]*\brel=["']canonical["'][^>]*>""", c.rendered_html, re.I)
    if tag and (href := re.search(r"""\bhref=["']([^"']+)["']""", tag[0], re.I)):
        try:
            target = urljoin(c.final_url, unescape(href[1]))
            if urlsplit(target).hostname == urlsplit(c.final_url).hostname:
                return (target.rstrip("/"), c.title.strip().casefold())
        except ValueError:
            pass
    return None


def candidate(site, base, href):
    if not isinstance(href, str) or not href.strip() or href.strip().startswith("#"):
        return None
    try:
        url = validate_url(urljoin(base, href.strip()))
        parsed = urlsplit(url)
        path = unquote(parsed.path).lower()
        bare = parsed._replace(query="").geturl()
        if not site.eligible_link(bare) or EXCLUDE.search(path) or ".." in path.split("/"):
            return None
        if any(c in path for c in ("\\", "{", "}", "<", ">", "\n", "\r", "\t")):
            return None
        if not parsed.query:
            return bare
        params = dict(parse_qsl(parsed.query, keep_blank_values=True))
        if params and params.keys() <= TRACKING:
            return bare
        if (parsed.hostname == "sede.madrid.es" and parsed.path.startswith("/portal/site/tramites/")
                and "vgnextoid" in params and params.keys() <= {"vgnextoid", "vgnextchannel", "vgnextfmt"}
                and all(re.fullmatch(r"[a-zA-Z0-9_-]+", value) for value in params.values())):
            return url
    except ValueError:
        pass
    return None


class Anchors(HTMLParser):
    """Use saved public hyperlinks without executing any of the archived scripts."""

    def __init__(self, base):
        super().__init__()
        self.base = base
        self.main = []
        self.other = []
        self.regions = []

    def handle_starttag(self, tag, attrs):
        if tag in {"main", "article", "nav", "header", "footer", "noscript", "template"}:
            self.regions.append(tag)
        if tag not in {"a", "base"}:
            return
        attrs = dict(attrs)
        href = attrs.get("href")
        if not href or "download" in attrs or "hidden" in attrs or attrs.get("aria-hidden") == "true":
            return
        if tag == "base":
            self.base = urljoin(self.base, href)
        elif not {"template", "noscript"}.intersection(self.regions):
            target = self.main if self.regions and self.regions[-1] in {"main", "article"} else self.other
            target.append(href)

    def handle_endtag(self, tag):
        if tag in self.regions:
            self.regions.remove(tag)


def usable(c, site, database):
    return (c.status == "ok" and c.http_status == 200 and c.final_url and site.in_scope(c.final_url)
            and not CHALLENGE.search((c.title or "").strip())
            and site.eligible_link(without_url_parameters(c.final_url))
            and not c.missing_text and text_key(c) and (c.main_word_count or 0) > 0
            and c.rendered_html and c.max_dom_depth is not None and c.analysis_metrics()["axe_status"] == "ok"
            and bool(read_screenshot(c.screenshot, database)))


class Sample:
    def __init__(self, site, discover_links=True):
        self.site = site
        self.discover_links = discover_links
        self.pages = {}
        self.texts = set()
        self.canonicals = set()
        self.seen = {page_key(site.seed_url)}
        self.links = {}
        self.excluded = []
        self.attempts = 0

    def add_links(self, base, hrefs, parent, depth):
        for href in hrefs:
            link = candidate(self.site, base, href)
            if link and page_key(link) not in self.seen:
                self.links.setdefault(page_key(link), (link, parent, depth))

    def add(self, c, source, live_links=None):
        self.seen.add(page_key(c.requested_url))
        if c.final_url:
            self.seen.add(page_key(c.final_url))
        if not usable(c, self.site, source):
            return False
        key = page_key(c.final_url)
        text = text_key(c)
        if c.main_text_source == "body" and text in {"vai al contenuto principale", "skip to main content", "skip to content"}:
            self.excluded.append((c.final_url, "only a skip link"))
            return False
        canonical = canonical_key(c)
        if key in self.pages or text in self.texts or canonical in self.canonicals:
            reason = "duplicate URL" if key in self.pages else "duplicate text" if text in self.texts else "canonical alias"
            self.excluded.append((c.final_url, reason))
            return False
        if len(self.pages) >= GOAL:
            return False
        self.pages[key] = (replace(c, rendered_html=None), source)
        self.texts.add(text)
        if canonical:
            self.canonicals.add(canonical)
        if self.discover_links and len(self.pages) < GOAL:
            if live_links is None:
                parser = Anchors(c.final_url)
                parser.feed(c.rendered_html)
                self.add_links(parser.base, parser.main + parser.other, c.final_url, c.depth + 1)
            else:
                self.add_links(c.final_url, live_links, c.final_url, c.depth + 1)
        return True

    def options(self, prefer_info=False):
        options = [v for k, v in self.links.items() if k not in self.seen]
        if prefer_info:
            options.sort(key=lambda v: not PUBLIC_INFO.search(urlsplit(v[0]).path))
        return options

    @property
    def engine(self):
        entry = next(iter(self.pages.values()))[0]
        name = (entry.browser_version or "").partition(" ")[0]
        return {"Firefox": "firefox", "WebKit": "webkit"}.get(name, "chrome")


def baseline(index, discover_links=True, hosts=None):
    sites = {urlsplit(s.seed_url).hostname: s for s in inventory()}
    with index.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    samples = {}
    with ExitStack() as stack:
        sources = {p: stack.enter_context(read_only(Path(p))) for p in {r["source_database"] for r in rows}}
        for r in sorted(rows, key=lambda x: (x["report_entry_url"] != "True", int(x["depth"]))):
            host = r["host"]
            if host not in samples:
                samples[host] = Sample(sites[host], discover_links and (not hosts or host in hosts))
            s = samples[host]
            record = sources[r["source_database"]].execute(
                "SELECT * FROM captures WHERE run_id=? AND requested_url=? AND captured_at=?",
                (r["run_id"], r["requested_url"], r["captured_at"])).fetchone()
            if not record or record["final_url"] != r["final_url"] or not usable(Capture(**record), s.site, Path(r["source_database"])):
                raise ValueError(f"Missing or incomplete source record for {host}")
            c = Capture(**record)
            if r["report_entry_url"] == "True" and c.depth != 0:
                # The page index can point to a later revisit of the same entry via a redirect.
                entry = sources[r["source_database"]].execute(
                    "SELECT * FROM captures WHERE run_id=? AND requested_url=? AND final_url=? AND depth=0",
                    (c.run_id, s.site.seed_url, c.final_url)).fetchone()
                if entry and usable(Capture(**entry), s.site, Path(r["source_database"])):
                    c = Capture(**entry)
            s.add(c, Path(r["source_database"]))
    return samples


def restore(samples, folder):
    path = folder / "captures.sqlite"
    if path.exists():
        with read_only(path) as db:
            ids = db.execute("SELECT rowid FROM captures ORDER BY rowid").fetchall()
            for item in ids:
                row = db.execute("SELECT * FROM captures WHERE rowid=?", (item[0],)).fetchone()
                c = Capture(**row)
                sample = samples[urlsplit(c.requested_url).hostname]
                sample.attempts += 1
                sample.add(c, path)


def policy(page, site, browser_check=False, entry_title=None):
    url = urljoin(site.seed_url, "/robots.txt")
    if browser_check:
        response = page.goto(url, wait_until="domcontentloaded")
        if not response:
            return None, "robots.txt did not load"
        if response.status in {404, 410}:
            return Protego.parse(""), f"HTTP {response.status}"
        if response.status != 200 or response.headers.get("cf-mitigated") == "challenge":
            return None, f"robots.txt HTTP {response.status}"
        if "text/plain" not in response.headers.get("content-type", "").lower():
            # A missing file may redirect to the normal home page. Never accept a
            # verification or maintenance page served at the robots URL itself.
            if (response.url == page.url == site.seed_url and site.seed_url != url
                    and entry_title and page.title() == entry_title and not CHALLENGE.search(entry_title)):
                return Protego.parse(response.text()), "robots.txt redirected to verified public homepage"
            return None, "robots.txt returned non-text content"
        return Protego.parse(response.text()), "HTTP 200"
    ua = page.evaluate("navigator.userAgent")
    response = page.context.request.get(url, headers={"User-Agent": ua}, timeout=20000)
    try:
        if response.status in {404, 410}:
            return Protego.parse(""), f"HTTP {response.status}"
        if response.status != 200:
            return None, f"robots.txt HTTP {response.status}"
        text = response.body().decode("utf-8-sig", "replace")
        if re.search(r"<(?:html|!doctype|body|script)\b", text, re.I):
            return None, "robots.txt returned HTML"
        return Protego.parse(text), "HTTP 200"
    finally:
        response.dispose()


def discover(page, sample):
    # Playwright's visible locator includes open shadow roots omitted by outerHTML.
    response = page.goto(sample.site.seed_url, wait_until="domcontentloaded")
    if not response or response.status != 200 or response.headers.get("cf-mitigated") == "challenge":
        return
    page.wait_for_timeout(5000)
    if sample.site.in_scope(page.url):
        links = page.locator("a[href]:visible").evaluate_all("els => els.map(el => el.href)")
        sample.add_links(page.url, links, page.url, 1)


def collect(sample, folder, extra, prefer_info=False, browser_check=False):
    site = sample.site
    path = folder / "captures.sqlite"
    detail = {"site": site.site_id, "browser": sample.engine, "before": len(sample.pages)}
    try:
        with open_page(30, sample.engine) as page, open_db(path) as db:
            entry = next(iter(sample.pages.values()))[0]
            rules, detail["policy"] = policy(page, site, browser_check, entry.title)
            if rules is None:
                return detail | {"reason": detail["policy"]}
            delay = max(4, rules.crawl_delay(CRAWLER_AGENT) or 0)
            rate = rules.request_rate(CRAWLER_AGENT)
            if rate and rate.requests:
                delay = max(delay, rate.seconds / rate.requests)
            last = time.monotonic()
            refreshed = False
            remaining = GOAL - len(sample.pages) + extra
            failures = 0
            while len(sample.pages) < GOAL and remaining:
                item = next((v for v in sample.options(prefer_info) if rules.can_fetch(v[0], CRAWLER_AGENT)), None)
                if not item:
                    if not refreshed and not sample.options() and rules.can_fetch(site.seed_url, CRAWLER_AGENT):
                        refreshed = True
                        time.sleep(max(0, last + delay - time.monotonic()))
                        last = time.monotonic()
                        discover(page, sample)
                        continue
                    return detail | {"reason": "rules excluded remaining links" if sample.options() else "no more eligible links"}
                url, parent, depth = item
                time.sleep(max(0, last + delay - time.monotonic()))
                last = time.monotonic()
                c = new_capture(folder.name, url, 3, 30, site_id=site.site_id, parent_url=parent, depth=depth)
                image = folder / "screenshots" / (hashlib.sha256(url.encode()).hexdigest() + ".png")
                denied = False

                def allowed(target):
                    nonlocal denied
                    denied = site.in_scope(target) and not rules.can_fetch(target, CRAWLER_AGENT)
                    return not denied and site.eligible_link(without_url_parameters(target))

                links = capture_page(page, c, allowed, image)
                if denied:
                    c.status = "robots_disallowed"
                if CHALLENGE.search((c.title or "").strip()):
                    c.status = "blocked"
                save(db, c)
                sample.attempts += 1
                remaining -= 1
                sample.add(c, path, links)
                if c.status == "blocked" or c.http_status in {401,403,429,451}:
                    return detail | {"reason": f"access restriction HTTP {c.http_status}"}
                failures = failures + 1 if c.status in {"browser_error", "timeout"} else 0
                if failures >= 2:
                    return detail | {"reason": c.error or c.status}
                if c.status == "browser_error" and any(v in (c.error or "") for v in ("UNKNOWN_HOST", "NAME_NOT_RESOLVED", "ERR_INTERNET_DISCONNECTED")):
                    return detail | {"reason": "DNS or connection error"}
        return detail | {"reason": "complete" if len(sample.pages) == GOAL else "attempt limit"}
    except Error as exc:
        return detail | {"reason": error_message(exc)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=range(1,7), default=5)
    parser.add_argument("--collect", action="store_true")
    parser.add_argument("--export", type=Path, help="Write the selected pages and per-site coverage into a new directory.")
    parser.add_argument("--prefer-info", action="store_true", help="Prioritize service and information pages.")
    parser.add_argument("--host", action="append")
    args = parser.parse_args()
    samples = baseline(args.index, discover_links=args.collect, hosts=args.host)
    print("Baseline:", len(samples), "sites,", sum(len(s.pages) for s in samples.values()), "distinct pages", flush=True)
    restore(samples, args.output)
    log = args.output / "progress.jsonl"
    finished = {r["host"]: r["reason"] for r in map(json.loads, log.read_text().splitlines())} if log.exists() else {}
    recheck = {h for h,r in finished.items() if r in {"robots.txt returned HTML", "robots.txt returned non-text content",
                                                      "robots.txt HTTP 500"}}
    jobs = {host:s for host,s in samples.items() if len(s.pages)<GOAL and
            (host in args.host if args.host else host not in finished)}
    print("Pending:", len(jobs), "sites,", sum(GOAL-len(s.pages) for s in jobs.values()), "pages", flush=True)
    if args.collect:
        with open_db(args.output / "captures.sqlite"):
            pass
        with log.open("a", encoding="utf-8") as file, ThreadPoolExecutor(max_workers=args.workers) as pool:
            tasks = {pool.submit(collect, s, args.output, 7, args.prefer_info, h in recheck): h for h,s in jobs.items()}
            for future in as_completed(tasks):
                host = tasks[future]
                s = samples[host]
                try:
                    result = future.result()
                except Exception as exc:
                    result = {"reason": f"{type(exc).__name__}: {exc}"}
                line = json.dumps(dict(result, host=host, total=len(s.pages), attempts=s.attempts))
                print(line, file=file, flush=True)
                print(line, flush=True)
    print("Total:", sum(len(s.pages) for s in samples.values()), "pages,", sum(len(s.pages)==GOAL for s in samples.values()), "complete sites")
    if args.export:
        from .expanded_report import export
        export(samples, args.output, args.export)
        print(args.export / "index.html")


if __name__ == "__main__":
    main()
