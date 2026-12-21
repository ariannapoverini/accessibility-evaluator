import base64
import csv
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from accessibility_evaluator.capture import new_capture
from accessibility_evaluator.storage import open_db, save


PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+dgRcAAAAASUVORK5CYII="
)


class ReportTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.db = self.root / "captures.sqlite"
        self.output = self.root / "report"

    def command(self, run_id):
        return subprocess.run([
            sys.executable, "-m", "accessibility_evaluator", "report", "--run-id", run_id,
            "--db", str(self.db), "--output-dir", str(self.output),
        ], capture_output=True, text=True, timeout=10)

    def test_export_classifies_attempts_and_preserves_evidence(self):
        first = new_capture("sample", "https://example.com/check", 3, 20, site_id="netherlandsworldwide", depth=1)
        first.final_url = "https://example.com/check?one=1&two=2"
        first.redirected = True
        first.title = "=unsafe title"
        first.http_status = 200
        first.main_text = "<script>unsafe()</script>"
        first.visible_element_count, first.visible_word_count = 6, 3
        first.actionable_element_count, first.static_text_node_count = 1, 2
        first.screenshot = "view.png"
        (self.root / first.screenshot).write_bytes(PNG)
        blocked = new_capture("sample", "https://example.com/denied", 3, 20, site_id="bol-nl", depth=0)
        blocked.status, blocked.http_status = "blocked", 403
        empty = new_capture("sample", "https://example.com/empty", 3, 20, site_id="eesti", depth=0)
        empty.http_status, empty.missing_text, empty.main_word_count = 200, True, 0
        other = new_capture("unrelated", "https://example.com/other", 3, 20)
        with open_db(self.db) as db:
            for capture in (first, blocked, empty, other):
                save(db, capture)
        database = self.db.read_bytes()

        result = self.command("sample")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.db.read_bytes(), database)
        html = (self.output / "index.html").read_text()
        self.assertIn("&lt;script&gt;unsafe()&lt;/script&gt;", html)
        self.assertNotIn(first.main_text, html)
        self.assertIn("?one=1&amp;two=2", html)
        self.assertIn("Missing main text", html)
        with (self.output / "results.csv").open(newline="") as report_csv:
            rows = {row["requested_url"]: row for row in csv.DictReader(report_csv)}
        self.assertEqual(set(rows), {first.requested_url, blocked.requested_url, empty.requested_url})
        captured = rows[first.requested_url]
        self.assertEqual((captured["page_type"], captured["structural_density"], captured["interactivity_ratio"]),
                         ("Interior page", "200.0", "0.5"))
        self.assertEqual(captured["title"], "'=unsafe title")
        self.assertEqual((self.output / captured["screenshot"]).read_bytes(), PNG)
        self.assertEqual(rows[blocked.requested_url]["sector"], "commerce")
        self.assertEqual(rows[blocked.requested_url]["interactivity_ratio"], "")
        self.assertEqual(rows[empty.requested_url]["outcome"], "missing_text")

    def test_missing_run_or_database_leaves_no_report(self):
        result = self.command("missing")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.db.exists())
        self.assertFalse(self.output.exists())

        with open_db(self.db):
            pass
        result = self.command("missing")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("No captures found for run 'missing'", result.stderr)
        self.assertFalse(self.output.exists())
