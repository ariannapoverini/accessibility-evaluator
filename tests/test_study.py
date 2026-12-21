import csv
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from accessibility_evaluator.assessment import navigation_assessment
from accessibility_evaluator.capture import METRIC_COLUMNS, new_capture
from accessibility_evaluator.readability import backfill, readability
from accessibility_evaluator.report import load_captures
from accessibility_evaluator.storage import open_db, save
from accessibility_evaluator.study import analyse_run, mann_whitney, spearman


TEXT = "The form was signed by Clara. The staff filed the form. " * 8


class StudyTest(unittest.TestCase):
    def test_readability_uses_documented_denominators(self):
        result = readability(TEXT, "en-IE", 88)
        self.assertEqual((result["words"], result["syllables"], result["sentences"], result["passive_sentences"]),
                         (88, 96, 16, 8))
        self.assertEqual(result["passive_voice_rate"], 0.5)
        self.assertAlmostEqual(result["syllables_per_word"], 96 / 88)
        self.assertAlmostEqual(result["flesch_kincaid_grade"], 0.39 * 5.5 + 11.8 * 96 / 88 - 15.59)
        self.assertAlmostEqual(result["gunning_fog"], 2.2)
        self.assertEqual(readability(TEXT, "nl", 88)["status"], "unsupported_language")
        self.assertEqual(readability("Read the guide.", "en", 3)["status"], "too_short")

    def test_legacy_database_backfill_preserves_capture_and_leaves_audit_missing(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "captures.sqlite"
            capture = new_capture("legacy", "https://example.org/", 3, 20)
            capture.main_text, capture.main_word_count, capture.language = TEXT, 88, "en"
            capture.rendered_html = "<main>Saved from the pilot.</main>"
            with open_db(path) as db:
                save(db, capture)
                for column in METRIC_COLUMNS:
                    db.execute(f"ALTER TABLE captures DROP COLUMN {column}")
            before, = load_captures(path, "legacy")
            self.assertIsNone(before.readability_json)
            with open_db(path) as db:
                self.assertEqual(backfill(db), {"ok": 1})
                self.assertEqual(backfill(db), {})
                saved = db.execute("SELECT rendered_html FROM captures").fetchone()
            after, = load_captures(path, "legacy")
            self.assertEqual(saved["rendered_html"], capture.rendered_html)
            self.assertEqual(after.captured_at, capture.captured_at)
            self.assertEqual(after.analysis_metrics()["readability_status"], "ok")
            self.assertIsNone(after.analysis_metrics()["axe_failure_rate"])

    def test_navigation_compares_common_links_and_reports_no_comparison(self):
        first = new_capture("run", "https://example.org/", 3, 20)
        second = new_capture("run", "https://example.org/other", 3, 20)
        first.language = second.language = "en"
        first.navigation_json = json.dumps([{"region": "header", "label": "primary", "links": ["/a", "/b", "/c"]}])
        second.navigation_json = json.dumps([{"region": "header", "label": "primary", "links": ["/b", "/new", "/a"]}])
        checks = navigation_assessment([first, second])
        self.assertEqual((checks["comparisons"], checks["reordered"]), (1, 1))
        self.assertEqual(checks["checks"][0]["second_order"], ["/b", "/a"])
        second.language = "nl"
        self.assertIsNone(navigation_assessment([first, second])["reordered"])

    def test_rank_tests_and_website_score_export(self):
        self.assertAlmostEqual(mann_whitney([1, 2, 3], [4, 5, 6])["p"], 0.1)
        self.assertEqual(mann_whitney([1, 2], [2, 3])["method"], "permutation")
        self.assertAlmostEqual(spearman([1, 2, 3, 4], [4, 3, 2, 1])["rho"], -1)
        self.assertAlmostEqual(spearman([1, 2, 3, 4], [4, 3, 2, 1])["p"], 1 / 12)
        self.assertEqual(spearman([2, 2, 2], [1, 2, 3])["status"], "constant_input")
        with TemporaryDirectory() as folder:
            path = Path(folder) / "captures.sqlite"
            output = Path(folder) / "analysis"
            urls = ("https://www.eesti.ee/", "https://www.suomi.fi/", "https://www.ikea.com/", "https://www.thomann.ie/")
            with open_db(path) as db:
                for number, url in enumerate(urls, start=1):
                    row = new_capture("fixture", url, 3, 20)
                    row.main_text, row.language, row.max_dom_depth = TEXT, "en", number
                    row.visible_element_count, row.visible_word_count = number * 4, 20
                    row.actionable_element_count, row.static_text_node_count = number, 10
                    row.readability_json = json.dumps({"status": "ok", "flesch_kincaid_grade": number + 5,
                                                       "gunning_fog": number + 6})
                    row.axe_json = json.dumps({"status": "ok", "passes": ["bypass"], "incomplete": [],
                                               "violations": [] if number < 3 else [{"id": "label", "nodes": []}]})
                    save(db, row)
                    if number == 1:
                        row.requested_url += "service"
                        save(db, row)
                save(db, new_capture("fixture", "https://www.fnac.com/", 3, 20))

            analyse_run(path, "fixture", output, [])
            with (output / "sites.csv").open(newline="", encoding="utf-8") as stream:
                sites = {row["website"]: row for row in csv.DictReader(stream)}
            self.assertEqual(len(sites), 5)
            self.assertGreater(float(sites["eesti.ee"]["cognitive_efficiency"]),
                               float(sites["thomann.ie"]["cognitive_efficiency"]))
            self.assertEqual(sites["fnac.com"]["cognitive_efficiency"], "")
            stats = json.loads((output / "statistics.json").read_text())
            self.assertEqual(stats["mann_whitney"]["max_dom_depth"]["government_n"], 2)
            self.assertEqual(stats["mann_whitney"]["max_dom_depth"]["commerce_n"], 2)
            self.assertEqual(stats["by_sector"]["government"]["usable_pages"], 3)
            self.assertEqual(stats["spearman"]["max_dom_depth:median_flesch_kincaid_grade"]["n"], 4)
            self.assertFalse(stats["benchmark"]["comparable"])
