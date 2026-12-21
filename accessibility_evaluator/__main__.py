import argparse
import json
import math
import sqlite3
from pathlib import Path

from .browser import BROWSERS, DEFAULT_BROWSER
from .capture import capture_single_page, new_capture, validate_url
from .dashboard import serve
from .pilot import crawl_site, load_sites
from .readability import backfill
from .report import generate_report
from .storage import open_db, save
from .study import analyse_run


def record(db, capture):
    save(db, capture)
    print(json.dumps(capture.summary(), ensure_ascii=False), flush=True)


def run_capture(db, args):
    capture = new_capture(args.run_id, validate_url(args.url), args.wait, args.timeout)
    capture_single_page(capture, browser_name=args.browser)
    record(db, capture)
    return int(capture.status != "ok")


def run_pilot(db, args):
    sites = {site.site_id: site for site in load_sites(args.registry)}
    selected = set(args.site or sites)
    if unknown := selected - sites.keys():
        raise ValueError(f"Unknown site IDs: {', '.join(sorted(unknown))}")
    if args.repeat_from == args.run_id:
        raise ValueError("Use a different run ID for the repeat.")
    replays = {}
    if args.repeat_from:
        for site_id in selected:
            rows = db.execute(
                "SELECT requested_url, parent_url, depth FROM captures "
                "WHERE run_id = ? AND site_id = ? AND status = 'ok' ORDER BY depth, rowid",
                (args.repeat_from, site_id),
            ).fetchall()
            if not rows:
                raise ValueError(f"Run {args.repeat_from!r} contains no successful captures for {site_id}.")
            replays[site_id] = rows
    for site_id, site in sites.items():
        if site_id in selected:
            for capture in crawl_site(site, args.run_id, args.wait, args.timeout, args.screenshots,
                                      replays.get(site_id), browser_name=args.browser):
                record(db, capture)
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__ or "Capture structural metrics from rendered pages.")
    commands = parser.add_subparsers(dest="command", required=True)
    capture = commands.add_parser("capture", help="Render and store one URL.")
    capture.add_argument("--url", required=True)
    pilot = commands.add_parser("pilot", help="Run or repeat a bounded crawl of the registry.")
    pilot.add_argument("--registry", type=Path, default=Path("pilot/sites.csv"))
    pilot.add_argument("--site", action="append", help="Restrict to this site ID. Repeat for multiple IDs.")
    pilot.add_argument("--repeat-from", help="Revisit the URLs successfully captured in an earlier run.")
    pilot.add_argument("--screenshots", type=Path, help="Save viewport screenshots to this directory.")
    report = commands.add_parser("report", help="Generate a local HTML report and CSV for a saved run.")
    report.add_argument("--output-dir", type=Path, required=True)
    report.add_argument("--registry", type=Path, action="append", help="Add a site registry for coverage labels. Repeat for multiple files.")
    historical = commands.add_parser("backfill-readability", help="Score the text already saved in SQLite.")
    historical.add_argument("--db", required=True, type=Path)
    historical.add_argument("--run-id", help="Limit to one saved run.")
    historical.add_argument("--force", action="store_true", help="Recompute previously scored text.")
    study = commands.add_parser("analyse", help="Export website scores and sector statistics for a saved run.")
    study.add_argument("--output-dir", required=True, type=Path)
    study.add_argument("--registry", type=Path, action="append", help="Add a site registry for sector labels.")
    dashboard = commands.add_parser("serve", help="Start the local crawl and results dashboard.")
    dashboard.add_argument("--db", type=Path, default=Path("output/pilot/captures.sqlite"))
    dashboard.add_argument("--port", type=int, default=8765)
    for command in (capture, pilot, dashboard):
        command.add_argument("--browser", choices=BROWSERS, default=DEFAULT_BROWSER,
                             help="Browser used for captures (default: chrome).")
    for command in (capture, pilot, report, study):
        command.add_argument("--run-id", required=True)
        command.add_argument("--db", required=True, type=Path)
    for command in (capture, pilot):
        command.add_argument("--wait", type=float, default=3.0, help="Seconds to wait after DOMContentLoaded (default: 3).")
        command.add_argument("--timeout", type=float, default=20.0, help="Navigation and script timeout in seconds.")

    args = parser.parse_args()
    if args.command == "serve":
        if not 0 <= args.port <= 65535:
            parser.error("--port must be between 0 and 65535.")
        try:
            serve(args.db, args.port, browser_name=args.browser)
        except (OSError, ValueError, sqlite3.Error) as error:
            parser.error(str(error))
        return 0
    if args.command == "backfill-readability":
        if not args.db.is_file():
            parser.error("The captures database does not exist.")
        try:
            with open_db(args.db) as db:
                if args.run_id is not None and not db.execute(
                    "SELECT 1 FROM captures WHERE run_id=? LIMIT 1", (args.run_id,)
                ).fetchone():
                    parser.error(f"No captures found for run {args.run_id!r}.")
                print(json.dumps(backfill(db, args.run_id, args.force)))
        except (ImportError, OSError, sqlite3.Error) as error:
            parser.error(str(error))
        return 0
    if not args.run_id.strip():
        parser.error("--run-id must contain at least one non-space character.")
    if args.command == "analyse":
        try:
            for path in analyse_run(args.db, args.run_id, args.output_dir, args.registry or []):
                print(path)
        except (ImportError, OSError, ValueError, sqlite3.Error) as error:
            parser.error(str(error))
        return 0
    if args.command == "report":
        try:
            for path in generate_report(args.db, args.run_id, args.output_dir, args.registry or []):
                print(path)
        except (ValueError, OSError, sqlite3.Error) as error:
            parser.error(str(error))
        return 0
    if not math.isfinite(args.wait) or args.wait < 0:
        parser.error("--wait must be finite and nonnegative.")
    if not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error("--timeout must be finite and positive.")
    try:
        with open_db(args.db) as db:
            return run_capture(db, args) if args.command == "capture" else run_pilot(db, args)
    except (ValueError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())
