"""Fill gaps in the fixed website inventory without repeating successful captures."""

import argparse
import csv
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import ExitStack, closing
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from .browser import BROWSERS
from .capture import Capture
from .dashboard import study_sites
from .pilot import crawl_site
from .report import copy_screenshot, query_captures, read_screenshot, render_report, report_row, site_metadata, write_csv
from .storage import open_db, save


@dataclass(frozen=True)
class Entry:
    capture: Capture
    database: Path
    complete: bool


def inventory():
    sites = study_sites(site_metadata([]).values())
    if len(sites) != 100 or len({urlsplit(s.seed_url).hostname for s in sites}) != len(sites):
        raise ValueError("Expected 100 distinct websites in WEBSITES.md.")
    return sites


def measured(capture, site):
    return (capture.status == "ok" and capture.depth == 0 and capture.requested_url == site.seed_url
            and bool(capture.final_url) and site.in_scope(capture.final_url)
            and capture.http_status == 200 and not capture.missing_text and bool((capture.main_text or "").strip())
            and (capture.main_word_count or 0) > 0 and capture.max_dom_depth is not None
            and capture.analysis_metrics()["axe_status"] == "ok")


def read_only(path):
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    return closing(db)


def select_entries(sites, paths):
    """Keep the newest measured entry, falling back to the last failed attempt."""
    by_url = {s.seed_url: s for s in sites}
    selected = {}
    for path in paths:
        with read_only(path) as db:
            for row in query_captures(db, "WHERE c.depth=0"):
                site = by_url.get(row.requested_url)
                if not site:
                    continue
                complete = measured(row, site) and bool(read_screenshot(row.screenshot, path)) and bool(db.execute(
                    "SELECT length(rendered_html) FROM captures WHERE run_id=? AND requested_url=?",
                    (row.run_id, row.requested_url)).fetchone()[0])
                prior = selected.get(site.site_id)
                if not prior or (complete, row.captured_at) > (prior.complete, prior.capture.captured_at):
                    selected[site.site_id] = Entry(row, path, complete)
    return selected


def capture_entry(site, run_id, directory, browser):
    # Each worker gets a separate Playwright context and a different host.
    with closing(crawl_site(site, run_id, 3, 30, directory / "screenshots" / run_id,
                            max_pages=1, browser_name=browser)) as pages:
        return next(pages)


def pending_sites(db, sites, saved, run_id, retry_dns):
    rows = db.execute("SELECT requested_url, status, http_status, error FROM captures WHERE run_id=?", (run_id,))
    attempted = {r["requested_url"]: r for r in rows}
    if retry_dns:
        retried = {r[0] for r in db.execute("SELECT requested_url FROM captures WHERE run_id=?", (run_id + "-dns",))}
        pending = {url for url, r in attempted.items()
                   if r["status"] == "browser_error" and r["http_status"] is None
                   and r["error"] in {"Page.goto: NS_ERROR_UNKNOWN_HOST", "Page.goto: net::ERR_NAME_NOT_RESOLVED"}}
        return [s for s in sites if s.site_id not in saved and s.seed_url in pending - retried]
    return [s for s in sites if s.site_id not in saved and s.seed_url not in attempted]


def fill_gaps(sites, saved, directory, browser, workers, retry_dns=False):
    directory.mkdir(parents=True, exist_ok=True)
    run_id = directory.name if browser == "firefox" else f"{directory.name}-{browser}"
    with open_db(directory / "captures.sqlite") as db:
        pending = pending_sites(db, sites, saved, run_id, retry_dns)
        if retry_dns:
            run_id += "-dns"
        print(f"{len(saved)} saved, {len(pending)} pending", flush=True)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            tasks = {pool.submit(capture_entry, s, run_id, directory, browser): s for s in pending}
            for task in as_completed(tasks):
                capture = task.result()
                save(db, capture)
                print(json.dumps({"site": tasks[task].site_id, "status": capture.status,
                                  "http": capture.http_status, "words": capture.main_word_count,
                                  "audit": capture.analysis_metrics()["axe_status"]}), flush=True)


def write_registry(sites, path):
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(asdict(sites[0])))
        writer.writeheader()
        writer.writerows(map(asdict, sites))


def export_selection(sites, selected, output):
    """Make a portable copy while preserving source run IDs and capture times."""
    if output.exists():
        raise ValueError(f"Choose a new report directory. {output} already exists.")
    if any(s.site_id not in selected for s in sites):
        raise ValueError("Some sites have no attempts yet. Collect the missing entries before exporting.")
    output.parent.mkdir(parents=True, exist_ok=True)
    metadata = {s.site_id: s for s in sites}
    with TemporaryDirectory(dir=output.parent) as temp:
        folder = Path(temp) / "report"
        (folder / "screenshots").mkdir(parents=True)
        write_registry(sites, folder / "sites.csv")
        rows = []
        with ExitStack() as stack:
            sources = {p: stack.enter_context(read_only(p)) for p in {e.database for e in selected.values()}}
            target = stack.enter_context(open_db(folder / "captures.sqlite"))
            for site in sites:
                entry = selected[site.site_id]
                c = entry.capture
                image = copy_screenshot(c.screenshot, entry.database, folder)
                c = replace(c, site_id=site.site_id, screenshot=image)
                if c.status == "ok" and not c.missing_text and not entry.complete:
                    c.status = "incomplete_evidence"
                rows.append(report_row(c, metadata, image))
                html, = sources[entry.database].execute(
                    "SELECT rendered_html FROM captures WHERE run_id=? AND requested_url=? AND captured_at=?",
                    (c.run_id, c.requested_url, c.captured_at)).fetchone()
                if entry.complete and not (image and html):
                    raise ValueError(f"Missing evidence for {site.site_id}.")
                save(target, replace(c, rendered_html=html))
        write_csv(folder / "results.csv", rows)
        (folder / "index.html").write_text(render_report(rows, None), encoding="utf-8")
        folder.rename(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("output/pilot/captures.sqlite"))
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--browser", choices=BROWSERS, default="firefox")
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=3)
    parser.add_argument("--export", type=Path, help="Create a combined report in a new directory.")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--collect", action="store_true", help="Visit missing entries once with the selected browser.")
    action.add_argument("--retry-dns", action="store_true", help="Retry only failed host lookups, once.")
    args = parser.parse_args()
    sites = inventory()
    additional = args.output_dir / "captures.sqlite"
    if additional.resolve() == args.source.resolve():
        parser.error("Choose an output directory separate from the source database.")
    paths = [args.source, additional] if additional.is_file() else [args.source]
    selected = select_entries(sites, paths)
    saved = {k for k, entry in selected.items() if entry.complete}
    if args.collect or args.retry_dns:
        fill_gaps(sites, saved, args.output_dir, args.browser, args.workers, args.retry_dns)
        selected = select_entries(sites, [args.source, additional])
        saved = {k for k, entry in selected.items() if entry.complete}
    print(f"Measured sites: {len(saved)}/{len(sites)}")
    print("Missing:", ", ".join(s.site_id for s in sites if s.site_id not in saved))
    if args.export:
        try:
            export_selection(sites, selected, args.export)
        except ValueError as error:
            parser.error(str(error))
        print(args.export / "index.html")


if __name__ == "__main__":
    main()
