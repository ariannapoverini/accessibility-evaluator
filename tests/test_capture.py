import csv
import json
import subprocess
import sys
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

from accessibility_evaluator.browser import open_page
from accessibility_evaluator.capture import SNAPSHOT
from accessibility_evaluator.dashboard import Dashboard
from accessibility_evaluator.report import generate_report
from accessibility_evaluator.storage import open_db


FIXTURE = Path(__file__).with_name("fixtures").joinpath("capture.html").read_bytes()
AUDIT_TEXT = "The report was signed by Clara. The staff filed the report. " * 8


class FixtureHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/slow":
            time.sleep(2)
            self.send_response_only(200)
            self.end_headers()
            return
        if self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "/fixture")
            self.end_headers()
            return
        if self.path == "/robots.txt":
            self.server.robots_requests += 1
            self.send_html("User-agent: *\nDisallow: /catalogue\n", content_type="text/plain")
            return
        if self.path == "/challenge":
            self.send_html("<main>Verification required</main>", headers={"cf-mitigated": "challenge"})
            return
        if self.path == "/consent":
            self.server.consent_user_agent = self.headers.get("User-Agent")
        pages = {
            "/": '<main><div class="cookie-notice"><a href="/cookies">Cookies</a></div>'
                 'Home <a href="/interior">Service</a> <a href="/catalogue">Catalogue</a>'
                 '<a href="/extra">Extra page</a></main>',
            "/interior": '<main>Interior <a href="/details">Details</a> <a href="/hours">Hours</a>'
                         '<a href="/extra">Extra page</a> <a href="/#top">Home</a></main>',
            "/catalogue": '<main>Catalogue</main>',
            "/details": '<main>Details <a href="/layer-four">Too deep</a></main>',
            "/hours": '<main>Hours</main>',
            "/extra": '<main>Extra page</main>',
            "/access-denied": "<main>Access denied</main>",
            "/iframe": '<main>Accessible main document</main><iframe src="/access-denied"></iframe>',
            "/rate-test": '<main><a href="/too-many">Rate limit</a><a href="/interior">Other</a></main>',
            "/too-many": "<main>Too many requests</main>",
            "/audit": f"""<!doctype html><html lang="en"><title>Audit fixture</title>
                <header><nav aria-label="Primary"><a href="/audit">Home</a><a href="/audit-details">Details</a></nav></header>
                <main><p>{AUDIT_TEXT}</p><a href="/audit-details">Learn more</a><script>
                const input = document.createElement('input'); input.id = 'live-input';
                document.querySelector('main').append(input);
                </script></main></html>""",
            "/audit-details": f"""<!doctype html><html lang="en"><title>Audit details</title>
                <header><nav aria-label="Primary"><a href="/audit-details">Details</a><a href="/audit">Home</a></nav></header>
                <main><p>{AUDIT_TEXT}</p><label for="task">Task</label><input id="task"></main></html>""",
            "/shadow": """<!doctype html><html lang="en"><title>Portal</title>
                <main><portal-app style="display:block"></portal-app></main>
                <script>
                document.querySelector("portal-app").attachShadow({mode:"open"}).innerHTML =
                    "<h1>Public services</h1><p>Welcome back</p><button>Apply now</button>";
                </script></html>""",
            "/consent": """<header>Site navigation</header><main><header><h1>Page heading</h1></header>
                <p>Primary text.</p></main><cookie-consent></cookie-consent><script>
                customElements.define('cookie-consent', class extends HTMLElement {
                    connectedCallback() {
                        this.attachShadow({mode: 'closed'}).innerHTML =
                            '<button>Cookie settings</button><button>Reject all</button>';
                    }
                });
                history.replaceState(null, '', '/consent?banner=true');
                </script>""",
        }
        if self.path == "/fixture":
            self.send_html(FIXTURE.decode())
        else:
            self.send_html(pages.get(self.path, "Not found"), status={
                "/access-denied": 403,
                "/too-many": 429,
            }.get(self.path, 200 if self.path in pages else 404))

    def send_html(self, text, status=200, content_type="text/html", headers=None):
        body = text.encode()
        self.send_response(status)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        pass


class CaptureTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), FixtureHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.origin = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def setUp(self):
        self.server.robots_requests = 0
        self.server.consent_user_agent = None
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.db = Path(directory.name) / "captures.sqlite"

    def command(self, *args, exit_code=0):
        result = subprocess.run(
            [sys.executable, "-m", "accessibility_evaluator", *args, "--db", str(self.db)],
            capture_output=True, text=True, timeout=90,
        )
        self.assertEqual(result.returncode, exit_code, result.stdout + result.stderr)
        return [json.loads(line) for line in result.stdout.splitlines()]

    def test_rendered_metrics_and_upsert(self):
        args = ("capture", "--url", self.origin + "/fixture", "--run-id", "fixture", "--wait", "0.4")
        first, = self.command(*args)
        second, = self.command(*args)
        self.assertNotEqual(first["captured_at"], second["captured_at"])
        self.assertEqual(second["http_status"], 200)
        self.assertEqual(second["max_dom_depth"], 3)
        self.assertEqual(second["visible_element_count"], 4)
        self.assertEqual(second["visible_word_count"], 4)
        self.assertEqual(second["structural_density"], 100)
        self.assertEqual(second["actionable_element_count"], 1)
        self.assertEqual(second["static_text_node_count"], 1)
        self.assertEqual(second["interactivity_ratio"], 1)
        with open_db(self.db) as db:
            row, = db.execute("SELECT * FROM captures")
        self.assertEqual(row["main_text"], "Read the guide. Continue")
        self.assertIn("<button>Continue</button>", row["rendered_html"])
        self.assertIn("Hidden action", row["rendered_html"])

    def test_timeout_is_recorded_without_metrics(self):
        self.command("capture", "--url", self.origin + "/slow", "--run-id", "timeout", "--timeout", "0.5", exit_code=1)
        with open_db(self.db) as db:
            row, = db.execute("SELECT * FROM captures")
        self.assertEqual(row["status"], "timeout")
        self.assertIsNone(row["max_dom_depth"])

    def test_redirect_and_http_block(self):
        row, = self.command("capture", "--url", self.origin + "/redirect", "--wait", "0.4", "--run-id", "redirect")
        self.assertEqual(row["final_url"], self.origin + "/fixture")
        self.assertEqual(json.loads(row["redirect_chain"])[0]["status"], 302)
        row, = self.command("capture", "--url", self.origin + "/access-denied", "--wait", "0", "--run-id", "blocked", exit_code=1)
        self.assertEqual((row["status"], row["http_status"]), ("blocked", 403))
        self.assertIsNone(row["actionable_element_count"])

    def test_only_main_document_controls_access_status(self):
        row, = self.command("capture", "--url", self.origin + "/iframe", "--wait", "0.4", "--run-id", "frame")
        self.assertEqual((row["status"], row["http_status"]), ("ok", 200))
        self.assertEqual(row["main_word_count"], 3)
        row, = self.command("capture", "--url", self.origin + "/challenge", "--wait", "0", "--run-id", "challenge",
                            exit_code=1)
        self.assertEqual((row["status"], row["http_status"]), ("blocked", 200))
        self.assertIn("cf-mitigated", row["error"])
        self.assertIsNone(row["main_word_count"])

    def test_content_header_shadow_consent_and_history_url(self):
        row, = self.command("capture", "--url", self.origin + "/consent", "--wait", "0", "--run-id", "consent")
        self.assertEqual((row["consent_banner"], row["actionable_element_count"]), (True, 0))
        self.assertEqual(row["http_status"], 200)
        self.assertEqual(row["final_url"], self.origin + "/consent?banner=true")
        with open_db(self.db) as db:
            self.assertEqual(db.execute("SELECT main_text FROM captures").fetchone()[0], "Page heading Primary text.")

    def test_firefox_captures_with_its_browser_identity(self):
        with sync_playwright() as playwright:
            if not Path(playwright.firefox.executable_path).is_file():
                self.skipTest("Install Playwright's Firefox browser to run this test.")
        row, = self.command("capture", "--browser", "firefox", "--url", self.origin + "/consent",
                            "--wait", "0", "--run-id", "firefox")
        self.assertTrue(row["browser_version"].startswith("Firefox "))
        self.assertEqual((row["status"], row["http_status"], row["axe_status"]), ("ok", 200, "ok"))
        self.assertEqual(row["final_url"], self.origin + "/consent?banner=true")
        self.assertIn("Firefox/", self.server.consent_user_agent)
        self.assertTrue(self.server.consent_user_agent.endswith("AccessibilityEvaluator/0.1"))

    def test_probe_prints_one_playwright_result(self):
        process = subprocess.run(
            [sys.executable, "-m", "accessibility_evaluator.browser_probe",
             "--url", self.origin + "/challenge", "--wait", "0"],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(process.returncode, 1, process.stdout + process.stderr)
        result = json.loads(process.stdout)
        self.assertEqual((result["framework"], result["status"], result["http_status"]), ("playwright", "challenge", 200))
        self.assertEqual(result["challenge_signal"], "cf-mitigated header")
        self.assertNotIn("main_text_preview", result)

    def test_webkit_uses_its_own_identity_and_audits_the_page(self):
        with sync_playwright() as playwright:
            if not Path(playwright.webkit.executable_path).is_file():
                self.skipTest("Install Playwright's WebKit browser to run this test.")
        row, = self.command("capture", "--browser", "webkit", "--url", self.origin + "/consent",
                            "--wait", "0", "--run-id", "webkit")
        self.assertTrue(row["browser_version"].startswith("WebKit "))
        self.assertEqual((row["status"], row["http_status"], row["axe_status"]), ("ok", 200, "ok"))
        self.assertIn("AppleWebKit/", self.server.consent_user_agent)
        self.assertTrue(self.server.consent_user_agent.endswith("AccessibilityEvaluator/0.1"))

    def test_shadow_counts_reach_database_ratios_and_csv(self):
        row, = self.command("capture", "--url", self.origin + "/shadow", "--run-id", "shadow", "--wait", "0")
        self.assertEqual(row["visible_word_count"], 6)
        self.assertEqual(row["visible_element_count"], 5)
        self.assertEqual(row["static_text_node_count"], 2)
        self.assertEqual(row["actionable_element_count"], 1)
        self.assertEqual(row["max_dom_depth"], 3)
        self.assertAlmostEqual(row["structural_density"], 500 / 6)
        self.assertEqual(row["interactivity_ratio"], 0.5)
        with open_db(self.db) as db:
            saved = db.execute("SELECT main_text, shadow_json FROM captures").fetchone()
            self.assertEqual(saved["main_text"], "Public services Welcome back Apply now")
            self.assertEqual(json.loads(saved["shadow_json"]), {
                "roots": 1, "visible_elements": 3, "visible_words": 6,
                "static_text_nodes": 2, "actionable_elements": 1,
            })
        report = self.db.parent / "report"
        generate_report(self.db, "shadow", report, [])
        with (report / "results.csv").open(newline="") as stream:
            exported, = csv.DictReader(stream)
        self.assertEqual(exported["shadow_visible_words"], "6")
        self.assertEqual(exported["shadow_roots"], "1")
        self.assertEqual(exported["visible_element_count"], "5")

    def test_nested_shadow_text_controls_and_navigation(self):
        with open_page(10) as page:
            page.set_content('<main><portal-app style="display:block;height:200px"></portal-app></main>')
            page.evaluate("""() => {
                const root = document.querySelector("portal-app").attachShadow({mode: "open"});
                root.innerHTML = '<nav aria-label="Primary"><a href="https://example.org/a">Menu</a></nav>' +
                    '<portal-panel></portal-panel><p hidden>Hidden</p>';
                root.querySelector("portal-panel").attachShadow({mode: "open"}).innerHTML =
                    '<h1>Public services</h1><p>Welcome back</p>';
            }""")
            after = page.evaluate(SNAPSHOT)
            self.assertEqual(after["main_text"], "Public services Welcome back")
            self.assertEqual(after["main_text_source"], "shadow_main")
            self.assertEqual(after["shadow"]["roots"], 2)
            self.assertEqual(after["visible_word_count"], 5)
            self.assertEqual(after["static_text_node_count"], 2)
            self.assertEqual(after["actionable_element_count"], 1)
            self.assertEqual(after["max_dom_depth"], 4)
            self.assertEqual(after["links"], ["https://example.org/a"])
            self.assertEqual(after["navigation"], [
                {"label": "primary", "region": "main", "links": ["https://example.org/a"]}])

    def test_slots_keep_order_and_count_assigned_or_fallback_content_once(self):
        with open_page(10) as page:
            page.set_content('<main>Before <x-card><span slot="label">Use pass</span>'
                             '<b>Unassigned</b></x-card> After</main>')
            page.evaluate("""() => {
                document.querySelector('x-card').attachShadow({mode:'open'}).innerHTML =
                    'Direct text <button><slot name="label">Unused</slot></button>' +
                    '<slot name="extra"><em>Fallback</em></slot>';
            }""")
            result = page.evaluate(SNAPSHOT)
            self.assertEqual(result["main_text"], "Before Direct text Use pass Fallback After")
            self.assertEqual(result["visible_word_count"], 7)
            self.assertEqual(result["main_word_count"], 7)
            self.assertEqual(result["shadow"]["visible_words"], 3)
            self.assertEqual(result["static_text_node_count"], 4)
            self.assertEqual(result["actionable_element_count"], 1)
            self.assertEqual(result["max_dom_depth"], 5)

    def test_ancestor_visibility_controls_and_disabled_state_cross_shadow_boundaries(self):
        with open_page(10) as page:
            page.set_content('<main><x-a role="button"></x-a><x-b inert></x-b>'
                             '<x-c style="opacity:0"></x-c><x-d hidden></x-d></main>')
            page.evaluate("""() => {
                const attach = (name, html) => {
                    document.querySelector(name).attachShadow({mode:'open'}).innerHTML = html;
                };
                attach('x-a', 'First action');
                attach('x-b', '<button>Disabled action</button><span>Details</span>');
                attach('x-c', '<p>Invisible</p><button>Ignore me</button>');
                attach('x-d', '<p>Invisible</p>');
            }""")
            result = page.evaluate(SNAPSHOT)
            self.assertEqual(result["main_text"], "First action Disabled action Details")
            self.assertEqual(result["visible_word_count"], 5)
            self.assertEqual(result["static_text_node_count"], 1)
            self.assertEqual(result["actionable_element_count"], 1)
            self.assertEqual(result["shadow"]["visible_elements"], 2)

    def test_rejection_pages_are_detected_without_flagging_ordinary_content(self):
        with open_page(10) as page:
            for markup in (
                "<title>Request Rejected</title><p>Please consult your administrator</p>",
                "<main>The requested URL was rejected. Please consult with your administrator.</main>",
                "<iframe>Request unsuccessful. Incapsula incident ID: 123</iframe>",
                "<audio id='captcha_audio'></audio><p>Testing whether you are a human visitor</p>",
                "<title>ROMA CAPITALE - Security block</title>",
            ):
                page.set_content(markup)
                self.assertTrue(page.evaluate(SNAPSHOT)["challenge"], markup)
            page.set_content("<main>Public application form</main><audio id='captcha_audio'></audio>")
            self.assertFalse(page.evaluate(SNAPSHOT)["challenge"])

    def test_dashboard_worker_captures_screenshot_and_audit(self):
        dashboard = Dashboard(self.db)
        run_id = dashboard.start({"mode": "url", "url": self.origin + "/fixture", "page_limit": 1, "wait_seconds": 0})
        with dashboard.lock:
            active = dashboard.active
        if active:
            worker = active[1]
            worker.join(30)
            self.assertFalse(worker.is_alive())
        result = dashboard.results(run_id)
        self.assertEqual((result["run"]["state"], result["run"]["pages"]), ("completed", 1))
        with open_db(self.db) as db:
            capture = db.execute("SELECT * FROM captures WHERE run_id=?", (run_id,)).fetchone()
        self.assertEqual(capture["status"], "ok")
        self.assertEqual(json.loads(capture["axe_json"])["status"], "ok")
        self.assertTrue(Path(capture["screenshot"]).read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))

    def local_registry(self, seed="/"):
        registry = self.db.parent / "sites.csv"
        registry.write_text(
            "site_id,sector,organisation,market,seed_url,language,scope_path,selection_source,tranco_rank\n"
            f"fixture,government,Fixture,IE,{self.origin}{seed},en,/,{self.origin}{seed},\n",
            encoding="utf-8",
        )
        return str(registry)

    def test_five_page_crawl_and_replay_skip_robots_preflight(self):
        args = ("pilot", "--registry", self.local_registry(), "--wait", "0")
        baseline = self.command(*args, "--run-id", "baseline")
        self.assertTrue(baseline[0]["consent_banner"])
        repeat = self.command(*args, "--run-id", "repeat", "--repeat-from", "baseline")
        expected = [
            ("/", 0, "ok"), ("/interior", 1, "ok"),
            ("/catalogue", 1, "ok"), ("/details", 2, "ok"), ("/hours", 2, "ok"),
        ]
        for rows in (baseline, repeat):
            self.assertEqual([(row["requested_url"].removeprefix(self.origin), row["depth"], row["status"])
                              for row in rows], expected)
        self.assertEqual(self.server.robots_requests, 0)

    def test_pilot_stops_a_site_after_rate_limit(self):
        rows = self.command("pilot", "--registry", self.local_registry("/rate-test"), "--wait", "0", "--run-id", "rate-test")
        self.assertEqual([(row["status"], row["http_status"]) for row in rows], [("ok", 200), ("blocked", 429)])

    def test_audit_captures_live_input_and_navigation_evidence(self):
        head, interior = self.command(
            "pilot", "--registry", self.local_registry("/audit"), "--wait", "0", "--run-id", "audit"
        )
        self.assertEqual(head["readability_status"], "ok")
        self.assertGreater(head["passive_voice_rate"], 0.35)
        self.assertEqual(head["axe_status"], "ok")
        self.assertEqual(interior["axe_status"], "ok")
        self.assertEqual((head["axe_input_failed_rules"], interior["axe_input_failed_rules"]), (1, 0))
        with open_db(self.db) as db:
            records = db.execute("SELECT axe_json, navigation_json FROM captures ORDER BY depth").fetchall()
        failed = json.loads(records[0]["axe_json"])["violations"]
        self.assertIn({"target": ["#live-input"], "impact": "critical"},
                      next(rule["nodes"] for rule in failed if rule["id"] == "label"))
        orders = [json.loads(record["navigation_json"])[0]["links"] for record in records]
        self.assertEqual(orders[0], orders[1][::-1])
