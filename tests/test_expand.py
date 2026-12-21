import csv
import json
import unittest
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from protego import Protego

from accessibility_evaluator.capture import new_capture
from accessibility_evaluator.expand import Sample, candidate, collect, page_key, policy, restore
from accessibility_evaluator.expanded_report import export
from accessibility_evaluator.inventory import read_only
from accessibility_evaluator.pilot import Site
from accessibility_evaluator.storage import open_db, save


class ExpandTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.host = "shop.example"
        self.site = Site("sample", "commerce", "Sample", "IE", "https://shop.example/en/", "en", "/en", "", "")
        self.sample = Sample(self.site)
        self.source = self.root / "source.sqlite"
        self.out = self.root / "collection"
        self.out.mkdir()
        (self.root / "page.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        self.base = self.make("", "Home")
        self.base.rendered_html = """<main><a href="/en/private">Private</a>
        <a href="/en/about">About</a><a href="/en/terms">Terms</a></main>
        <a href="/en/cart">Cart</a><a href="https://elsewhere.example/">External</a>"""
        with open_db(self.source) as db:
            save(db, self.base)
        self.sample.add(self.base, self.source)

    def make(self, path, text):
        url = self.site.seed_url + path
        return new_capture("source", url, 3, 30, site_id="sample", depth=int(bool(path)), http_status=200,
                           final_url=url, main_text=text, main_word_count=len(text.split()), screenshot="page.png",
                           max_dom_depth=2, rendered_html="<p>Page</p>", title="Shop",
                           axe_json='{"status":"ok","violations":[],"passes":["label"],"incomplete":[]}')

    def test_links_stay_in_scope(self):
        seed = self.site.seed_url
        for href in ("#heading", "/fr", "/en/a.pdf", "/en/login/start", "/en/product?color=blue",
                     "/en/%2e%2e/private", "/en/checkout", "//elsewhere.example/en/", "/en/delete/order"):
            self.assertIsNone(candidate(self.site, seed, href))
        self.assertEqual(candidate(self.site, seed, "shirts?utm_source=home#shirt"), seed+"shirts")
        self.assertEqual(page_key(seed+"shirts#top"), page_key(seed+"shirts/?ref=tracking"))
        self.assertEqual(len(self.sample.options()), 3)

    def test_count_only_distinct_usable_captures(self):
        spinner = self.make("loading", "Vai al contenuto principale")
        spinner.main_text_source = "body"
        self.assertFalse(self.sample.add(spinner, self.source))
        self.assertEqual(self.sample.excluded[-1][1], "only a skip link")
        for path, text in [("again", " HOME "), ("unusable", "")]:
            self.assertFalse(self.sample.add(self.make(path, text), self.source))
        a, b = self.make("one", "First"), self.make("two", "Second")
        a.rendered_html = b.rendered_html = '<link rel="canonical" href="/en/shop"><p>Page</p>'
        self.assertTrue(self.sample.add(a, self.source))
        self.assertFalse(self.sample.add(b, self.source))
        for i in range(12):
            self.sample.add(self.make(f"more{i}", f"Another {i}"), self.source)
        self.assertEqual(len(self.sample.pages), 10)

    def test_only_accept_html_redirect_to_known_home(self):
        page = Mock()
        response = page.goto.return_value
        response.status = 200
        response.headers = {"content-type": "text/html"}
        response.text.return_value = "<html><title>Shop</title></html>"
        page.title.return_value = "Shop"
        page.url = response.url = "https://shop.example/robots.txt"
        self.assertIsNone(policy(page, self.site, True, "Shop")[0])
        page.url = response.url = self.site.seed_url
        self.assertIsNotNone(policy(page, self.site, True, "Shop")[0])
        page.title.return_value = "Maintenance"
        self.assertIsNone(policy(page, self.site, True, "Shop")[0])

    def test_policy_and_stop_on_challenge(self):
        rules = Protego.parse("User-agent: *\nDisallow: /en/private")
        def deny(page, c, check, image):
            c.status, c.http_status = "blocked", 403
            return []
        with patch("accessibility_evaluator.expand.open_page", return_value=nullcontext(object())), \
             patch("accessibility_evaluator.expand.policy", return_value=(rules, "HTTP 200")), \
             patch("accessibility_evaluator.expand.time.sleep"), \
             patch("accessibility_evaluator.expand.capture_page", side_effect=deny) as capture:
            result = collect(self.sample, self.out, 1)
        self.assertIn("403", result["reason"])
        self.assertEqual(capture.call_count, 1)
        self.assertEqual(capture.call_args.args[1].requested_url, self.site.seed_url+"about")

    def test_export_preserves_original_run_and_restores_without_recrawling(self):
        c = self.make("about", "About")
        c.run_id = self.out.name
        c.screenshot = str(self.root / "page.png")
        with open_db(self.out / "captures.sqlite") as db:
            save(db, c)
        samples = {self.host: self.sample}
        restore(samples, self.out)
        self.assertEqual(len(self.sample.pages), 2)
        self.assertNotIn(c.final_url, [link for link, _, _ in self.sample.options()])
        (self.out / "progress.jsonl").write_text(json.dumps({"host":self.host,"reason":"no more eligible links"}))
        report = self.root / "report"
        export(samples, self.out, report)
        with (report/"sites.csv").open(encoding="utf-8-sig") as file:
            item, = csv.DictReader(file)
            self.assertEqual((item["retained"],item["new_pages"],item["remaining"]),("1","1","8"))
        with read_only(report/"captures.sqlite") as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM captures WHERE run_id='combined'").fetchone()[0], 2)
            self.assertEqual(db.execute("SELECT COUNT(DISTINCT source_run) FROM provenance").fetchone()[0], 2)
        self.assertIn("pages.html#capture-1", (report/"index.html").read_text())
        self.assertIn("Selected pages", (report/"pages.html").read_text())
