import csv
import hashlib
import sqlite3
from collections import Counter
from contextlib import closing
from dataclasses import dataclass, fields
from html import escape
from pathlib import Path
from string import Template
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from .axe import AXE_METRICS
from .capture import SHADOW_FIELDS, Capture, validate_url
from .pilot import load_sites
from .readability import READABILITY_METRICS
from .storage import capture_columns


ROOT = Path(__file__).resolve().parent.parent
ASSETS = Path(__file__).with_name("report_assets")
SECTORS = {"government": "E-government", "commerce": "E-commerce", "": "Unclassified"}
OUTCOMES = {
    "ok": "Usable capture", "missing_text": "Missing main text", "blocked": "Blocked",
    "timeout": "Timed out", "browser_error": "Browser error", "http_error": "HTTP error",
    "out_of_scope": "Out-of-scope redirect", "non_html": "Non-HTML response",
    "no_body": "Missing page body", "robots_unavailable": "Robots file unavailable",
    "robots_disallowed": "Disallowed by robots file",
}
CSV_FIELDS = (
    "run_id", "site_id", "site", "sector", "market", "page_type", "depth", "requested_url",
    "final_url", "title", "status", "outcome", "http_status", "error", "redirected", "redirect_chain",
    "consent_banner", "missing_text", "captured_at", "browser_version", "wait_seconds", "timeout_seconds",
    "language", "main_text_source", "main_word_count", "max_dom_depth", "visible_element_count",
    "visible_word_count", "structural_density", "actionable_element_count", "static_text_node_count",
    "interactivity_ratio", "screenshot", "readability_status", "readability_method", "readability_model",
    *READABILITY_METRICS, "axe_status", "axe_version", "axe_ruleset", *AXE_METRICS,
)


@dataclass(frozen=True)
class ReportRow:
    capture: Capture
    key: str
    site: str
    sector: str
    market: str
    screenshot: str | None

    @property
    def outcome(self):
        if self.capture.status == "ok" and (self.capture.missing_text or not (self.capture.main_text or "").strip()):
            return "missing_text"
        return self.capture.status

    @property
    def page_type(self):
        return {None: "Single URL", 0: "Entry page"}.get(self.capture.depth, "Interior page")


def load_captures(db_path, run_id):
    uri = db_path.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        captures = query_captures(db, "WHERE c.run_id = ?", (run_id,))
    if not captures:
        raise ValueError(f"No captures found for run {run_id!r}.")
    return captures


def query_captures(db, selection, parameters=()):
    available = capture_columns(db)
    columns = ", ".join(
        f"c.{field.name}" if field.name in available else f"NULL AS {field.name}"
        for field in fields(Capture) if field.name != "rendered_html"
    )
    rows = db.execute(
        f"SELECT {columns} FROM captures AS c {selection} ORDER BY c.site_id, c.depth, c.captured_at, c.requested_url",
        parameters,
    )
    return [Capture(**row) for row in rows]


def site_metadata(registries):
    defaults = [ROOT / "pilot" / name for name in ("retired.csv", "reserve.csv", "sites.csv")]
    paths = [path for path in defaults if path.is_file()] + registries
    sites = {}
    for path in paths:
        sites.update((site.site_id, site) for site in load_sites(path))
    return sites


def website_key(url):
    parsed = urlsplit(url)
    host = parsed.hostname.removeprefix("www.").rstrip(".")
    if parsed.port is None or parsed.port == {"http": 80, "https": 443}.get(parsed.scheme):
        return host
    host = f"[{host}]" if ":" in host else host
    return f"{host}:{parsed.port}"


def read_screenshot(reference, db_path):
    if not reference:
        return None
    path = Path(reference)
    if path.suffix.lower() != ".png" or (not path.is_absolute() and ".." in path.parts):
        return None
    candidates = (path,)
    if not path.is_absolute():
        candidates = (path, ROOT / path, db_path.parent / path, db_path.parent / path.parent.name / path.name)
    for candidate in candidates:
        if candidate.is_file():
            content = candidate.read_bytes()
            if content.startswith(b"\x89PNG\r\n\x1a\n"):
                return content
    return None


def copy_screenshot(reference, db_path, staging):
    if content := read_screenshot(reference, db_path):
        asset = f"screenshots/{hashlib.sha256(content).hexdigest()}.png"
        (staging / asset).write_bytes(content)
        return asset
    return None


def report_row(capture, sites, screenshot=None):
    site = sites.get(capture.site_id)
    key = capture.site_id or urlsplit(capture.requested_url).hostname or capture.requested_url
    return ReportRow(capture, key, site.organisation if site else key,
                     site.sector if site else "", site.market if site else "", screenshot)


def make_rows(captures, sites, db_path, staging):
    for capture in captures:
        yield report_row(capture, sites, copy_screenshot(capture.screenshot, db_path, staging))


def coverage(rows):
    outcomes = Counter(row.outcome for row in rows)
    return (len({row.key for row in rows}), len({row.key for row in rows if row.outcome == "ok"}),
            len(rows), outcomes["ok"], outcomes["blocked"], outcomes["missing_text"],
            len(rows) - sum(outcomes[key] for key in ("ok", "blocked", "missing_text")))


def label(outcome):
    return OUTCOMES.get(outcome, outcome.replace("_", " ").capitalize())


def display(value):
    return "—" if value is None or value == "" else escape(str(value))


def numeric(value, precision=0):
    return "—" if value is None else f"{value:.{precision}f}"


def yes_no(value):
    return "—" if value is None else "Yes" if value else "No"


def url_link(url):
    if url:
        try:
            validate_url(url)
        except ValueError:
            return display(url)
        return f'<a href="{escape(url)}" rel="noreferrer">{escape(url)}</a>'
    return "—"


def render_details(row, index):
    c = row.capture
    metrics = c.analysis_metrics()
    details = {
        "Requested URL": url_link(c.requested_url), "Final URL": url_link(c.final_url),
        "Redirected": yes_no(c.redirected), "HTTP status": display(c.http_status),
        "Consent banner detected": yes_no(c.consent_banner), "Capture time (UTC)": display(c.captured_at),
        "Source run": display(c.run_id), "Browser version": display(c.browser_version),
        "Render wait (seconds)": display(c.wait_seconds),
        "Navigation timeout (seconds)": display(c.timeout_seconds), "Crawl hop": display(c.depth),
        "Parent page": url_link(c.parent_url), "Page language": display(c.language),
        "Main text source": display(c.main_text_source), "Main-content words": display(c.main_word_count),
        "Visible elements": display(c.visible_element_count), "Visible words": display(c.visible_word_count),
        "Actionable elements": display(c.actionable_element_count), "Static text nodes": display(c.static_text_node_count),
        "Readability status": display(metrics["readability_status"]),
        "Flesch–Kincaid grade": numeric(metrics["flesch_kincaid_grade"], 1),
        "Gunning Fog": numeric(metrics["gunning_fog"], 1),
        "Passive sentences": numeric(100 * metrics["passive_voice_rate"], 1) + "%"
        if metrics["passive_voice_rate"] is not None else "—",
        "Syllables per word": numeric(metrics["syllables_per_word"], 2),
        "Axe-core status": display(metrics["axe_status"]), "Axe-core version": display(metrics["axe_version"]),
        "Failed rules": display(metrics["axe_failed_rules"]), "Rules needing review": display(metrics["axe_incomplete_rules"]),
    }
    if c.shadow_json:
        shadow = c.shadow_metrics()
        details.update({
            "Open shadow roots": display(shadow["shadow_roots"]),
            "Visible elements in shadow trees": display(shadow["shadow_visible_elements"]),
            "Visible words in shadow trees": display(shadow["shadow_visible_words"]),
            "Actionable elements in shadow trees": display(shadow["shadow_actionable_elements"]),
            "Static text nodes in shadow trees": display(shadow["shadow_static_text_nodes"]),
        })
    fields_html = "".join(f"<div><dt>{name}</dt><dd>{value}</dd></div>" for name, value in details.items())
    screenshot = ""
    if row.screenshot:
        screenshot = (f'<h4>Viewport screenshot</h4><a class="screenshot" href="{row.screenshot}">'
                      f'<img src="{row.screenshot}" loading="lazy" alt="Browser capture of {escape(c.title or row.site)}"></a>')
    elif c.screenshot:
        screenshot = '<p class="muted">Screenshot file unavailable.</p>'
    content = escape(c.main_text) if c.main_text and c.main_text.strip() else '<span class="muted">No main text recorded.</span>'
    error = f'<p class="capture-error">{escape(c.error)}</p>' if c.error else ""
    return f'''<tr id="details-{index}" class="detail-row" hidden>
<td colspan="7"><section class="details" aria-labelledby="detail-title-{index}">
<h3 id="detail-title-{index}">{display(c.title or row.site)}</h3>
{error}<dl class="detail-fields">{fields_html}</dl>
<div class="evidence"><div><h4>Extracted main text</h4><p class="main-text">{content}</p></div>{f'<div>{screenshot}</div>' if screenshot else ''}</div>
</section></td></tr>'''


def render_row(row, index):
    c = row.capture
    tone = {"ok": "good", "missing_text": "review"}.get(row.outcome, "failure")
    title = c.title or ""
    site = escape(row.site)
    context = f"{SECTORS.get(row.sector, row.sector)} · {row.page_type}"
    return f'''<tr class="capture-row" id="capture-{index}" data-site="{escape(row.key)}" data-outcome="{escape(row.outcome)}">
<th scope="row"><button class="detail-toggle" type="button" aria-expanded="false" aria-controls="details-{index}" aria-describedby="page-title-{index}">{site}<span aria-hidden="true" class="chevron"></span></button>
<span class="page-context">{escape(context)}</span><span class="page-title" id="page-title-{index}">{escape(title or c.requested_url)}</span></th>
<td><span class="status {tone}">{escape(label(row.outcome))}</span></td><td>{display(c.http_status)}</td>
<td>{numeric(c.wait_seconds, 1)} s</td><td>{display(c.max_dom_depth)}</td>
<td>{numeric(c.structural_density, 1)}</td><td>{numeric(c.interactivity_ratio, 2)}</td></tr>
{render_details(row, index)}'''


def options(values):
    return "".join(f'<option value="{escape(value)}">{escape(name)}</option>' for value, name in values)


def render_report(rows, run_id, *, selected_pages=False):
    total = coverage(rows)
    cards = [(total[0], "Sites attempted"), (total[2], "Pages attempted"),
             (total[3], "Usable captures"), (total[2] - total[3], "Pages needing review")]
    heading, run_label = "Capture report", "Run"
    note = "A usable capture has status OK and extracted main text. Counts cover sites and pages attempted in this run."
    if selected_pages:
        heading, run_label = "Selected pages", "Combined sample"
        dates = [row.capture.captured_at[:10] for row in rows]
        run_id = f"{min(dates)} to {max(dates)}"
        cards = [(total[0], "Websites"), (total[2], "Distinct pages"),
                 (sum(row.capture.analysis_metrics()["axe_status"] == "ok" for row in rows), "Completed axe audits"),
                 (sum(row.capture.analysis_metrics()["flesch_kincaid_grade"] is not None for row in rows), "Readability scores")]
        note = ('Counts cover the selected pages across runs and browsers. Expand a row for its source and evidence. '
                '<a href="index.html">See coverage by website</a> or <a href="attempts.csv">download the collection attempts</a>.')
    if run_id is None:
        heading, run_label = "Inventory coverage", "Combined captures"
        dates = [row.capture.captured_at[:10] for row in rows]
        run_id = f"{min(dates)} to {max(dates)}"
        cards = [(f"{total[1] / total[0]:.0%}", "Site coverage"), (total[0], "Listed sites"),
                 (total[1], "Measured sites"), (total[0] - total[1], "Sites without measurements")]
        note = ("One entry per website across runs. Each measured site has rendered HTML, main text, a screenshot, "
                "DOM depth and a completed axe audit. Browser engines and dates vary. Expand a row to see its source.")
    stats = "".join(f'<div class="stat"><dt>{name}</dt><dd>{value}</dd></div>' for value, name in cards)
    sectors = []
    for sector in sorted({row.sector for row in rows}, key=lambda key: (key == "", SECTORS.get(key, key))):
        values = coverage([row for row in rows if row.sector == sector])
        sectors.append(f'<tr><th scope="row">{escape(SECTORS.get(sector, sector))}</th>' +
                       "".join(f"<td>{value}</td>" for value in values) + "</tr>")
    site_options = options(sorted({row.key: row.site for row in rows}.items(), key=lambda pair: pair[1].casefold()))
    status_options = options(sorted(((key, label(key)) for key in {row.outcome for row in rows}), key=lambda pair: pair[1]))
    template = (ASSETS / "index.html").read_text(encoding="utf-8")
    if selected_pages:
        template = template.replace("Sites attempted", "Sites included").replace("Pages attempted", "Pages included")
    return Template(template).substitute(
        heading=heading, run_label=run_label, run_id=escape(run_id), coverage_note=note,
        styles=(ASSETS / "report.css").read_text(encoding="utf-8"),
        script=(ASSETS / "report.js").read_text(encoding="utf-8"), stats=stats,
        sectors="".join(sectors), total=total[2], sites=site_options, statuses=status_options,
        captures="".join(render_row(row, index) for index, row in enumerate(rows, 1)),
    )


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as output:
        export_csv(output, rows)


def export_csv(output, rows):
    # Preserve the original CSV schema when reproducing a historical run.
    rows = list(rows)
    columns = CSV_FIELDS
    if any(row.capture.shadow_json for row in rows):
        columns += tuple(f"shadow_{key}" for key in SHADOW_FIELDS)
    writer = csv.DictWriter(output, fieldnames=columns)
    writer.writeheader()
    for row in rows:
        values = row.capture.summary() | {
            "site": row.site, "sector": row.sector, "market": row.market, "page_type": row.page_type,
            "outcome": row.outcome, "screenshot": row.screenshot,
        }
        writer.writerow({name: csv_value(values[name]) for name in columns})


def csv_value(value):
    if isinstance(value, str) and value.lstrip()[:1] in {"=", "+", "-", "@"}:
        return "'" + value
    return value


def generate_report(db_path, run_id, output_dir, registries):
    captures = load_captures(db_path, run_id)
    sites = site_metadata(registries)
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output_dir) as directory:
        staging = Path(directory)
        (staging / "screenshots").mkdir()
        rows = list(make_rows(captures, sites, db_path.resolve(), staging))
        (staging / "index.html").write_text(render_report(rows, run_id), encoding="utf-8")
        write_csv(staging / "results.csv", rows)
        assets = list((staging / "screenshots").iterdir())
        if assets:
            (output_dir / "screenshots").mkdir(exist_ok=True)
            for asset in assets:
                asset.replace(output_dir / "screenshots" / asset.name)
        for filename in ("results.csv", "index.html"):
            (staging / filename).replace(output_dir / filename)
    return output_dir / "index.html", output_dir / "results.csv"
