import csv
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import patch

from accessibility_evaluator.capture import new_capture
from accessibility_evaluator.dashboard import ApiError, Dashboard
from accessibility_evaluator.storage import open_db, save


class DashboardTest(unittest.TestCase):
    def test_aggregate_picks_one_crawl_per_website_by_coverage_then_recency(self):
        with TemporaryDirectory() as directory:
            dashboard = Dashboard(Path(directory) / "captures.sqlite")
            with open_db(dashboard.db_path) as db:
                def add(run, day, url, dom_depth=None, status="ok"):
                    capture = new_capture(run, url, 0, 20)
                    capture.captured_at = f"2026-11-{day:02d}T08:00:00+00:00"
                    capture.status = status
                    if dom_depth is not None:
                        capture.main_text = "Usable text."
                        capture.max_dom_depth = dom_depth
                    save(db, capture)

                add("first", 1, "https://www.example.org/", 100)
                add("first", 1, "https://www.example.org/earlier", 120)
                add("best", 2, "https://example.org/", 10)
                add("best", 2, "https://example.org/details", 14)
                add("best", 2, "https://example.org/blocked", status="blocked")
                add("latest", 3, "https://www.example.org:443/", 90)
                add("latest", 3, "https://www.example.org:443/empty")
                add("latest", 3, "http://example.net/", 40)
                add("latest", 3, "http://example.net:4000/", status="timeout")
                db.execute("INSERT INTO dashboard_runs VALUES ('active', 'Active', 'running', ?, NULL, '[]', 3, 0, NULL)",
                           ("2026-11-04T08:00:00+00:00",))
                add("active", 4, "https://example.org/", 200)
                add("active", 4, "https://example.org/live-1", 210)
                add("active", 4, "https://example.org/live-2", 220)

            results = dashboard.aggregate()
            self.assertEqual(results["counts"], (3, 2, 5, 3, 1, 0, 1))
            sites = {site["key"]: site for site in results["websites"]}
            self.assertEqual(set(sites), {"example.org", "example.net", "example.net:4000"})
            self.assertEqual(sites["example.org"]["medians"]["max_dom_depth"], 12)
            self.assertEqual(results["medians"]["max_dom_depth"], 26)
            self.assertEqual(sites["example.net:4000"]["outcome"], "unavailable")
            selected = [page for page in results["pages"] if page["website"] == "example.org"]
            self.assertEqual({page["run_id"] for page in selected}, {"best"})
            self.assertEqual({page["outcome"] for page in selected}, {"ok", "blocked"})
            self.assertEqual({page["run_id"] for page in dashboard.results("latest")["pages"]}, {"latest"})

            output = io.StringIO()
            dashboard.aggregate_export(output)
            exported = {row["website"]: row for row in csv.DictReader(io.StringIO(output.getvalue()))}
            self.assertEqual(set(exported), set(sites))
            self.assertEqual(exported["example.org"]["median_max_dom_depth"], "12.0")

    def test_stopping_preserves_the_page_already_in_flight(self):
        with TemporaryDirectory() as directory:
            dashboard = Dashboard(Path(directory) / "captures.sqlite")
            ready, release = Event(), Event()
            attempts = []

            def crawl(site, run_id, wait, timeout, screenshots, *, max_pages, browser_name):
                self.assertEqual(browser_name, "chrome")
                attempts.append((site.seed_url, max_pages))
                ready.set()
                if not release.wait(5):
                    raise RuntimeError("The fixture crawl was not released.")
                capture = new_capture(run_id, site.seed_url, wait, timeout, site_id=site.site_id, depth=0)
                capture.main_text = "The first page was captured."
                yield capture
                attempts.append(("second page", max_pages))

            settings = {"mode": "url", "url": "https://example.org/", "page_limit": 2, "wait_seconds": 0}
            with patch("accessibility_evaluator.dashboard.crawl_site", side_effect=crawl):
                run_id = dashboard.start(settings)
                worker = dashboard.active[1]
                try:
                    self.assertTrue(ready.wait(5))
                    with self.assertRaisesRegex(ApiError, "already in progress"):
                        dashboard.start(settings)
                    dashboard.stop_run(run_id)
                    self.assertEqual(dashboard.list_runs()[0]["state"], "stopping")
                finally:
                    release.set()
                    worker.join(5)

            self.assertFalse(worker.is_alive())
            self.assertEqual(attempts, [(settings["url"], 2)])
            results = dashboard.results(run_id)
            self.assertEqual((results["run"]["state"], results["run"]["pages"]), ("stopped", 1))
            self.assertEqual(results["pages"][0]["outcome"], "ok")
