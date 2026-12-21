import csv
import io
import json
import re
import sqlite3
from collections import defaultdict
from contextlib import closing
from dataclasses import asdict
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Event, Lock, Thread
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from .assessment import MEDIAN_METRICS, measurements, metric_medians, score_cohort, site_assessment
from .browser import DEFAULT_BROWSER
from .capture import validate_url
from .pilot import LAYER_CAPS, Site, crawl_site, load_sites
from .report import (
    ROOT, SECTORS, ReportRow, coverage, csv_value, export_csv, label, load_captures, query_captures, read_screenshot,
    report_row, site_metadata, website_key,
)
from .storage import open_db, save


ASSETS = Path(__file__).with_name("dashboard_assets")
STATIC = {"/": ("index.html", "text/html"), "/app.css": ("app.css", "text/css"),
          "/app.js": ("app.js", "text/javascript")}
WEBSITE_CSV_FIELDS = ("website", "site", "sector", "market", "pages_attempted", "usable_pages",
                      *(f"median_{metric}" for metric in MEDIAN_METRICS), "readability_pages", "axe_pages",
                      "navigation_comparisons", "navigation_reordered", "complete_pages", "cognitive_efficiency")
RUNS = """
CREATE TABLE IF NOT EXISTS dashboard_runs (
    run_id TEXT PRIMARY KEY, name TEXT NOT NULL, state TEXT NOT NULL, started_at TEXT NOT NULL,
    finished_at TEXT, targets TEXT NOT NULL, page_limit INTEGER NOT NULL, wait_seconds REAL NOT NULL,
    error TEXT
)
"""


def now():
    return datetime.now(UTC).isoformat(timespec="seconds")


def study_sites(registered):
    inventory = ROOT / "WEBSITES.md"
    if not inventory.is_file():
        return list(registered)
    known = {urlsplit(site.seed_url).hostname: site for site in registered}
    sites = []
    sector = ""
    for line in inventory.read_text(encoding="utf-8").splitlines():
        if line.startswith("## E-government"):
            sector = "government"
        elif line.startswith("## E-commerce"):
            sector = "commerce"
        elif match := re.match(r"^\|\s*([^|]+?)\s*\|\s*([A-Z]{2})\s*\|[^|]+\|\s*<(https?://[^>]+)>\s*\|", line):
            name, market, url = match.groups()
            url = validate_url(url)
            host = urlsplit(url).hostname
            sites.append(known.get(host) or Site(host, sector, name, market, url, "", "/", "", ""))
    return sites or list(registered)


def row_medians(rows):
    return metric_medians(measurements(row.capture) for row in rows if row.outcome == "ok")


def summarize(rows, medians):
    sectors = []
    for key, name in SECTORS.items():
        group = [row for row in rows if row.sector == key]
        if group:
            sectors.append({"name": name, "counts": coverage(group)})
    pages = [
        row.capture.summary() | {
            "screenshot": bool(row.screenshot), "website": row.key, "site": row.site,
            "sector": SECTORS.get(row.sector, row.sector), "market": row.market,
            "outcome": row.outcome, "outcome_label": label(row.outcome), "page_type": row.page_type,
        } for row in rows
    ]
    return {"counts": coverage(rows), "sectors": sectors, "medians": medians, "pages": pages}


def snapshot_rank(rows):
    return (
        sum(row.outcome == "ok" for row in rows),
        min(datetime.fromisoformat(row.capture.captured_at) for row in rows),
        rows[0].capture.run_id,
    )


class ApiError(ValueError):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


class Dashboard:
    def __init__(self, db_path, *, browser_name=DEFAULT_BROWSER):
        self.db_path = db_path.resolve()
        self.browser_name = browser_name
        self.lock = Lock()
        self.active = None
        self.stop = Event()
        self.metadata = site_metadata([])
        self.pilot = load_sites(ROOT / "pilot" / "sites.csv") if (ROOT / "pilot" / "sites.csv").is_file() else []
        self.inventory = study_sites(self.metadata.values())
        with open_db(self.db_path) as db:
            db.execute(RUNS)
            db.execute("UPDATE dashboard_runs SET state='interrupted', finished_at=? "
                       "WHERE state IN ('running','stopping')", (now(),))

    def list_runs(self):
        with open_db(self.db_path) as db:
            captures = db.execute("SELECT run_id, MIN(captured_at) AS started_at, COUNT(*) AS pages "
                                  "FROM captures GROUP BY run_id").fetchall()
            runs = {row["run_id"]: dict(row) | {"name": row["run_id"], "state": "completed"} for row in captures}
            for row in db.execute("SELECT * FROM dashboard_runs"):
                record = dict(row)
                record["targets"] = len(json.loads(record["targets"]))
                runs[row["run_id"]] = runs.get(row["run_id"], {"pages": 0}) | record
        return sorted(runs.values(), key=lambda run: run["started_at"], reverse=True)

    def data(self, run_id):
        run = next((run for run in self.list_runs() if run["run_id"] == run_id), None)
        if run is None:
            raise ApiError("That run was not found.", 404)
        sites = self.metadata.copy()
        with open_db(self.db_path) as db:
            if job := db.execute("SELECT targets FROM dashboard_runs WHERE run_id=?", (run_id,)).fetchone():
                sites.update((site["site_id"], Site(**site)) for site in json.loads(job["targets"]))
        rows = [report_row(capture, sites, capture.screenshot) for capture in load_captures(self.db_path, run_id)] if run["pages"] else []
        return run, rows

    def results(self, run_id):
        run, rows = self.data(run_id)
        return {"run": run} | summarize(rows, row_medians(rows))

    def best_snapshots(self):
        with open_db(self.db_path) as db:
            captures = query_captures(db, """
                LEFT JOIN dashboard_runs AS job ON job.run_id = c.run_id
                WHERE job.state IS NULL OR job.state NOT IN ('running', 'stopping')
            """)
            job_sites = {
                (job["run_id"], site["site_id"]): Site(**site)
                for job in db.execute("SELECT run_id, targets FROM dashboard_runs")
                for site in json.loads(job["targets"])
            }
        known = {website_key(site.seed_url): site for site in (*self.metadata.values(), *self.inventory)}
        candidates = defaultdict(lambda: defaultdict(list))
        for capture in captures:
            key = website_key(capture.requested_url)
            site = known.get(key) or job_sites.get((capture.run_id, capture.site_id))
            row = ReportRow(capture, key, site.organisation if site else key,
                            site.sector if site else "", site.market if site else "", capture.screenshot)
            candidates[key][capture.run_id].append(row)
        return [max(runs.values(), key=snapshot_rank) for _, runs in sorted(candidates.items())]

    def aggregate(self):
        snapshots = self.best_snapshots()
        websites = self.website_results(snapshots)
        rows = [row for group in snapshots for row in group]
        return {"websites": websites} | summarize(rows, metric_medians(site["medians"] for site in websites))

    def website_results(self, snapshots):
        websites = []
        for group in snapshots:
            first = group[0]
            usable = sum(row.outcome == "ok" for row in group)
            outcome = "ok" if usable else "unavailable"
            assessment = site_assessment(group)
            assessment["navigation"].pop("checks")
            websites.append(assessment | {
                "key": first.key, "site": first.site, "sector": SECTORS.get(first.sector, first.sector), "market": first.market,
                "pages": len(group), "usable_pages": usable, "outcome": outcome,
                "outcome_label": "Has usable pages" if usable else "No usable pages",
            })
        score_cohort(websites)
        return sorted(websites, key=lambda site: (site["site"].casefold(), site["key"]))

    def aggregate_export(self, output):
        writer = csv.writer(output)
        writer.writerow(WEBSITE_CSV_FIELDS)
        for site in self.website_results(self.best_snapshots()):
            fields = (*map(csv_value, (site["key"], site["site"], site["sector"], site["market"])),
                      site["pages"], site["usable_pages"], *(site["medians"][metric] for metric in MEDIAN_METRICS),
                      site["readability_pages"], site["axe_pages"], site["navigation"]["comparisons"],
                      site["navigation"]["reordered"], site["complete_pages"], site["cognitive_efficiency"])
            writer.writerow(fields)

    def capture_detail(self, run_id, url, columns):
        with open_db(self.db_path) as db:
            row = db.execute(f"SELECT {columns} FROM captures WHERE run_id=? AND requested_url=?", (run_id, url)).fetchone()
        if row is None:
            raise ApiError("That capture was not found.", 404)
        return dict(row)

    def targets(self, payload):
        mode = payload.get("mode")
        if mode == "url":
            url = validate_url(str(payload.get("url", "")).strip())
            host = urlsplit(url).hostname
            return [Site(host, "", host, "", url, "", "/", "", "")]
        if mode == "pilot" and self.pilot:
            return self.pilot
        if mode == "inventory":
            sector = payload.get("sector", "")
            if sector not in SECTORS:
                raise ApiError("Select a sector from the inventory.")
            sites = [site for site in self.inventory if not sector or site.sector == sector]
            if sites:
                return sites
        raise ApiError("Choose a URL or a site group with entries.")

    def start(self, payload):
        if not isinstance(payload, dict):
            raise ApiError("Expected crawl settings.")
        sites = self.targets(payload)
        name = str(payload.get("name", "")).strip()
        if len(name) > 80:
            raise ApiError("Use 80 characters or fewer for the crawl name.")
        limit = payload.get("page_limit", 2)
        wait = payload.get("wait_seconds", 3)
        if type(limit) is not int or not 1 <= limit <= sum(LAYER_CAPS):
            raise ApiError("Use between one and five pages per site.")
        if type(wait) not in (int, float) or not 0 <= wait <= 15:
            raise ApiError("Use a render wait between 0 and 15 seconds.")
        run_id = f"crawl-{datetime.now(UTC):%Y%m%d}-{uuid4().hex[:8]}"
        name = name or (sites[0].organisation if len(sites) == 1 else f"{len(sites)}-site crawl")
        with self.lock:
            if self.active:
                raise ApiError("A crawl is already in progress.", 409)
            with open_db(self.db_path) as db:
                db.execute("INSERT INTO dashboard_runs (run_id,name,state,started_at,targets,page_limit,wait_seconds) "
                           "VALUES (?,?,'running',?,?,?,?)",
                           (run_id, name, now(), json.dumps([asdict(site) for site in sites]), limit, wait))
            self.stop.clear()
            worker = Thread(target=self.crawl, args=(run_id, sites, limit, wait), daemon=True)
            self.active = (run_id, worker)
            worker.start()
        return run_id

    def crawl(self, run_id, sites, limit, wait):
        error = None
        try:
            with open_db(self.db_path) as db:
                for site in sites:
                    if self.stop.is_set():
                        break
                    path = self.db_path.parent / "dashboard-images" / run_id
                    with closing(crawl_site(site, run_id, wait, 20, path, max_pages=limit,
                                            browser_name=self.browser_name)) as captures:
                        while not self.stop.is_set():
                            capture = next(captures, None)
                            if capture is None:
                                break
                            save(db, capture)
        except Exception as exc:
            error = str(exc)
        finally:
            with self.lock:
                state = "failed" if error is not None else "stopped" if self.stop.is_set() else "completed"
                try:
                    with open_db(self.db_path) as db:
                        db.execute("UPDATE dashboard_runs SET state=?,finished_at=?,error=? WHERE run_id=?",
                                   (state, now(), error, run_id))
                finally:
                    self.active = None

    def stop_run(self, run_id):
        with self.lock:
            if not self.active or self.active[0] != run_id:
                raise ApiError("That crawl is no longer in progress.", 409)
            with open_db(self.db_path) as db:
                db.execute("UPDATE dashboard_runs SET state='stopping' WHERE run_id=?", (run_id,))
            self.stop.set()

    def shutdown(self):
        with self.lock:
            active = self.active
            self.stop.set()
        if active:
            active[1].join(timeout=30)


class DashboardServer(ThreadingHTTPServer):
    def __init__(self, port, dashboard):
        super().__init__(("127.0.0.1", port), DashboardHandler)
        self.dashboard = dashboard
        self.hosts = {f"{host}:{self.server_port}" for host in ("localhost", "127.0.0.1")}


class DashboardHandler(BaseHTTPRequestHandler):
    def respond(self, content, media_type, status=200, filename=None):
        self.send_response(status)
        self.send_header("Content-Type", media_type)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'")
        self.send_header("Content-Length", str(len(content)))
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(content)

    def send_json(self, data, status=200):
        self.respond(json.dumps(data).encode(), "application/json; charset=utf-8", status)

    def dispatch(self, action):
        try:
            if self.headers.get("Host") not in self.server.hosts:
                raise ApiError("Use the local dashboard address.", 403)
            action()
        except (BrokenPipeError, ConnectionResetError):
            return
        except ValueError as error:
            self.send_json({"error": str(error)}, getattr(error, "status", 400))
        except Exception as error:
            self.log_error("%s", error)
            self.send_json({"error": "The dashboard could not finish that request. Check the server terminal."}, 500)

    def do_GET(self):
        self.dispatch(self.get)

    def do_POST(self):
        self.dispatch(self.post)

    def get(self):
        dashboard = self.server.dashboard
        request = urlsplit(self.path)
        query = parse_qs(request.query)
        run_id = query.get("run", [""])[0]
        page_url = query.get("url", [""])[0]
        if request.path == "/favicon.ico":
            self.respond(b"", "image/x-icon", 204)
        elif request.path in STATIC:
            name, media_type = STATIC[request.path]
            self.respond((ASSETS / name).read_bytes(), media_type + "; charset=utf-8")
        elif request.path == "/api/runs":
            self.send_json({"runs": dashboard.list_runs(), "pilot_count": len(dashboard.pilot),
                            "inventory_counts": {key: sum(site.sector == key for site in dashboard.inventory)
                                                 for key in ("government", "commerce")},
                            "inventory_total": len(dashboard.inventory)})
        elif request.path == "/api/results":
            self.send_json(dashboard.results(run_id))
        elif request.path == "/api/aggregate":
            self.send_json(dashboard.aggregate())
        elif request.path == "/api/page":
            record = dashboard.capture_detail(
                run_id, page_url, "main_text, length(rendered_html) AS html_size, readability_json, axe_json"
            )
            record["readability"] = json.loads(record.pop("readability_json") or "null")
            record["audit"] = json.loads(record.pop("axe_json") or "null")
            self.send_json(record)
        elif request.path == "/api/screenshot":
            row = dashboard.capture_detail(run_id, page_url, "screenshot")
            image = read_screenshot(row["screenshot"], dashboard.db_path)
            if not image:
                raise ApiError("This capture has no available screenshot.", 404)
            self.respond(image, "image/png")
        elif request.path == "/api/source":
            row = dashboard.capture_detail(run_id, page_url, "rendered_html")
            if row["rendered_html"] is None:
                raise ApiError("This capture has no saved HTML.", 404)
            self.respond(row["rendered_html"].encode(), "text/plain; charset=utf-8", filename="capture.html")
        elif request.path in {"/api/export", "/api/aggregate/export"}:
            buffer = io.StringIO(newline="")
            if request.path == "/api/aggregate/export":
                dashboard.aggregate_export(buffer)
                filename = "website-results.csv"
            else:
                _, rows = dashboard.data(run_id)
                export_csv(buffer, rows)
                filename = "results.csv"
            self.respond(buffer.getvalue().encode(), "text/csv; charset=utf-8", filename=filename)
        else:
            raise ApiError("This page was not found.", 404)

    def post(self):
        if self.headers.get("Origin") != f"http://{self.headers.get('Host')}":
            raise ApiError("Start or stop a crawl from the local dashboard.", 403)
        length = int(self.headers.get("Content-Length", "0"))
        if self.headers.get_content_type() != "application/json" or not 0 < length <= 8192:
            raise ApiError("Expected a JSON request with crawl settings.")
        payload = json.loads(self.rfile.read(length))
        if self.path == "/api/runs":
            self.send_json({"run_id": self.server.dashboard.start(payload)}, 202)
        elif self.path == "/api/stop" and isinstance(payload, dict):
            self.server.dashboard.stop_run(payload.get("run_id"))
            self.send_json({"state": "stopping"}, 202)
        else:
            raise ApiError("This action was not found.", 404)


def serve(db_path, port, *, browser_name=DEFAULT_BROWSER):
    db_path = db_path.resolve()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = db_path.with_name(f".{db_path.name}.dashboard-lock")
    with closing(sqlite3.connect(lock_path, timeout=0)) as lock:
        try:
            lock.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError as error:
            if error.sqlite_errorcode in {sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED}:
                raise ValueError("A dashboard is already using this database.") from error
            raise
        dashboard = Dashboard(db_path, browser_name=browser_name)
        with DashboardServer(port, dashboard) as server:
            print(f"Accessibility evaluator running at http://127.0.0.1:{server.server_port}", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                dashboard.shutdown()
