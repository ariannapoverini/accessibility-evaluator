import csv
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from accessibility_evaluator.capture import new_capture
from accessibility_evaluator.inventory import export_selection, inventory, pending_sites, select_entries
from accessibility_evaluator.pilot import Site
from accessibility_evaluator.storage import open_db, save


class InventoryTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.first = self.folder / "first.sqlite"
        self.later = self.folder / "later.sqlite"
        self.sites = [Site(k, "commerce", k, "IE", f"https://{k}.example/", "en", "/", "", "")
                      for k in ("one", "two", "three")]
        (self.folder / "page.png").write_bytes(b"\x89PNG\r\n\x1a\n")

    def entry(self, index, **changes):
        site = self.sites[index]
        c = new_capture("first", site.seed_url, 3, 20, site_id=site.site_id, depth=0, http_status=200,
                        final_url=site.seed_url, main_text="Real content", main_word_count=2, screenshot="page.png",
                        rendered_html="<main>Real content</main>", max_dom_depth=2,
                        axe_json='{"status":"ok","violations":[],"passes":["label"],"incomplete":[]}')
        return replace(c, **changes)

    def test_inventory_matches_fixed_hosts(self):
        sites = inventory()
        self.assertEqual(len(sites), 100)
        self.assertEqual(sum(site.sector == "government" for site in sites), 50)
        self.assertEqual(sum(site.sector == "commerce" for site in sites), 50)

    def test_combined_report_keeps_source_dates_and_counts_each_site_once(self):
        first = self.entry(0)
        with open_db(self.first) as db:
            save(db, first)
            save(db, self.entry(1, axe_json=None))
        with open_db(self.later) as db:
            save(db, self.entry(0, run_id="later", status="blocked"))
            save(db, self.entry(1, run_id="later"))
            save(db, self.entry(2, run_id="later", status="blocked", http_status=403, main_text=None))
        original = self.first.read_bytes()
        entries = select_entries(self.sites, [self.first, self.later])
        self.assertEqual([entries[s.site_id].complete for s in self.sites], [True, True, False])
        output = self.folder / "report"
        export_selection(self.sites, entries, output)
        self.assertEqual(self.first.read_bytes(), original)
        with (output / "results.csv").open(newline="") as file:
            rows = list(csv.DictReader(file))
        self.assertEqual([r["run_id"] for r in rows], ["first", "later", "later"])
        self.assertEqual(rows[0]["captured_at"], first.captured_at)
        self.assertTrue((output / rows[0]["screenshot"]).is_file())
        self.assertIn("Inventory coverage", (output / "index.html").read_text())
        with open_db(output / "captures.sqlite") as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM captures WHERE status='ok'").fetchone()[0], 2)

    def test_incomplete_or_unrelated_evidence_is_excluded(self):
        with open_db(self.first) as db:
            for index, changes in enumerate([
                {"http_status": 403}, {"status": "blocked"}, {"main_text": "  "}, {"max_dom_depth": None},
                {"axe_json": '{"status":"error"}'}, {"rendered_html": ""}, {"screenshot": "missing.png"},
                {"final_url": "https://other.example/"}, {"depth": 1}, {"requested_url": "https://other.example/"},
            ]):
                save(db, self.entry(0, run_id=str(index), **changes))
        entries = select_entries(self.sites, [self.first])
        self.assertFalse(any(item.complete for item in entries.values()))
        with self.assertRaises(ValueError):
            export_selection(self.sites, entries, self.folder / "report")

    def test_resume_skips_previous_attempts_and_only_retries_dns_once(self):
        with open_db(self.first) as db:
            save(db, self.entry(0, status="browser_error", error="Page.goto: NS_ERROR_UNKNOWN_HOST", http_status=None))
            save(db, self.entry(1, status="blocked", http_status=403))
            self.assertEqual(pending_sites(db, self.sites, set(), "first", False), [self.sites[2]])
            self.assertEqual(pending_sites(db, self.sites, {"three"}, "first", False), [])
            self.assertEqual(pending_sites(db, self.sites, set(), "first", True), [self.sites[0]])
            save(db, self.entry(0, run_id="first-dns", status="blocked"))
            self.assertEqual(pending_sites(db, self.sites, set(), "first", True), [])
