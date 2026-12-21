"""Export a multi-run sample with one row per distinct page and a coverage table."""

import csv
import json
from collections import Counter
from contextlib import ExitStack
from dataclasses import replace
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory

from .assessment import site_assessment
from .capture import STRUCTURAL_METRICS
from .expand import GOAL
from .inventory import read_only, write_registry
from .report import SECTORS, copy_screenshot, csv_value, render_report, report_row, write_csv
from .storage import open_db, save


def table_csv(path, records, fields=None):
    with path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=fields or records[0].keys())
        writer.writeheader()
        for row in records:
            writer.writerow({k: csv_value(v) for k, v in row.items()})


def summary_html(records):
    total = sum(r["pages"] for r in records)
    added = sum(r["new_pages"] for r in records)
    count = len(records)
    full = sum(r["remaining"] == 0 for r in records)
    rows = []
    for r in sorted(records, key=lambda x: (-x["remaining"], x["website"].casefold())):
        cells = "".join(f'<td>{r[k]}</td>' for k in ("retained", "new_pages", "pages", "remaining"))
        rows.append(f"""<tr data-sector="{escape(r['sector'])}" data-gap="{r['remaining']}">
        <th scope="row"><a href="pages.html#capture-{r['first_row']}">{escape(r['website'])}</a>
        <small>{escape(r['host'])}</small></th><td>{escape(SECTORS[r['sector']])}</td>{cells}
        <td><meter min="0" max="{GOAL}" value="{r['pages']}" aria-label="Pages collected">{r['pages']}</meter>
        {escape(r['outcome'])}</td></tr>""")
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Page coverage by website</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;color:#172f3f;background:#f5f6f3;font:16px/1.5 system-ui,sans-serif}}
header{{background:#172f3f;color:white}}main,header div{{margin:auto;max-width:76rem;padding:1.75rem}}
h1{{line-height:1.1;margin:.3rem 0;font-size:clamp(2rem,4vw,3rem);letter-spacing:-.04em}}
p{{margin:.75rem 0}}a{{color:#005c57;text-underline-offset:.2em}}header a{{color:#bef3e8}}
nav,label{{display:flex;flex-wrap:wrap;gap:.8rem;align-items:center}}section{{display:flex;flex-wrap:wrap;gap:.75rem}}
section p{{flex:1;min-width:9rem;padding:1rem;background:white;border:1px solid #d6dfdd;border-radius:.5rem}}
strong{{display:block;font-size:1.6rem}}form{{display:flex;gap:1.2rem;align-items:center;flex-wrap:wrap;margin:1.3rem 0}}
input,select{{font:inherit;padding:.45rem;max-width:100%}}input[type=checkbox]{{width:1.1rem;height:1.1rem}}
:focus-visible{{outline:3px solid #aa5a04;outline-offset:3px}}main div{{overflow:auto}}table{{border-collapse:collapse;width:100%;background:white;font-size:.92rem}}
th,td{{padding:.72rem .8rem;border-bottom:1px solid #d6dfdd;text-align:left}}thead{{background:#e2ebe8}}
td:nth-child(n+3):nth-child(-n+6){{text-align:center;font-variant-numeric:tabular-nums}}small,meter{{display:block}}
small{{color:#526371;font-weight:400}}meter{{width:100%;min-width:8rem}}td:last-child{{font-size:.84rem}}
</style>
<header><div>Accessibility evaluator<h1>Page coverage by website</h1>
<p>Up to {GOAL} distinct pages per website. Each link opens that site's first capture in the page report.</p>
<nav><a href="sites.csv">Website counts</a><a href="results.csv">All measured pages</a>
<a href="pages.html">Browse evidence</a><a href="attempts.csv">Collection attempts</a>
<a href="excluded.csv">Excluded pages</a><a href="ten-pages-per-site.csv">Sites with ten pages</a>
<a href="remaining.csv">Remaining gaps</a></nav></div></header>
<main><section aria-label="Coverage"><p><strong>{total} / {count*GOAL}</strong>Distinct pages</p>
<p><strong>{added}</strong>New pages</p><p><strong>{full} / {count}</strong>Sites at ten</p>
<p><strong>{count*GOAL-total}</strong>Pages still needed</p></section>
<p>Counts combine saved and newly measured pages across dates and browser engines.
Each has main text, an HTML snapshot, a screenshot, DOM depth and a completed axe audit.
Readability depends on language and text length.</p>
<form onsubmit="return false"><label>Website <input type="search" id="query"></label>
<label>Sector <select id="sector"><option value="">All</option><option value="government">E-government</option>
<option value="commerce">E-commerce</option></select></label>
<label><input id="gaps" type="checkbox"> Only sites below ten</label>
<output id="found" aria-live="polite">{count} sites</output></form>
<div tabindex="0" role="region" aria-label="Pages by website"><table><thead><tr>
<th scope="col">Website</th><th scope="col">Sector</th><th scope="col">Retained</th><th scope="col">New</th>
<th scope="col">Total</th><th scope="col">Missing</th><th scope="col">Collection outcome</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div></main>
<script>
const q=document.querySelector('#query'), sector=document.querySelector('#sector'), gaps=document.querySelector('#gaps');
document.querySelector('form').addEventListener('input',()=>{{
 let n=0;
 for(const row of document.querySelectorAll('tbody tr')){{
  row.hidden=!row.cells[0].textContent.toLowerCase().includes(q.value.toLowerCase().trim()) ||
   (sector.value && sector.value!==row.dataset.sector) || (gaps.checked && row.dataset.gap==='0');
  if(!row.hidden)n++;
 }}
 document.querySelector('#found').textContent=n+(n===1?' site':' sites');
}});
</script></html>"""


def export(samples, folder, destination):
    if destination.exists():
        raise ValueError(f"{destination} already exists. Choose a new report directory.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    metadata = {s.site.site_id: s.site for s in samples.values()}
    progress = {r["host"]: r for r in map(json.loads, (folder / "progress.jsonl").read_text().splitlines())}
    review_file = folder / "review.json"
    reviews = json.loads(review_file.read_text(encoding="utf-8")) if review_file.exists() else {}
    new_db = folder / "captures.sqlite"
    attempts = []
    selected = {c.requested_url for s in samples.values() for c, p in s.pages.values() if p == new_db}
    with read_only(new_db) as db:
        for record in db.execute("SELECT site_id, requested_url, captured_at, status, http_status, title, "
                                 "missing_text, json_extract(axe_json,'$.status') AS audit FROM captures ORDER BY rowid"):
            entry = dict(record)
            entry["included"] = entry["requested_url"] in selected
            attempts.append(entry)
    by_site = Counter(r["site_id"] for r in attempts)
    rows, counts, excluded = [], [], []
    with TemporaryDirectory(dir=destination.parent) as tmp:
        dest = Path(tmp) / "report"
        (dest / "screenshots").mkdir(parents=True)
        with ExitStack() as stack:
            sources = {p: stack.enter_context(read_only(p)) for p in {p for s in samples.values() for c,p in s.pages.values()}}
            db = stack.enter_context(open_db(dest / "captures.sqlite"))
            db.execute("CREATE TABLE provenance (requested_url TEXT PRIMARY KEY, source_run TEXT, source_db TEXT)")
            for host, s in sorted(samples.items(), key=lambda item: item[1].site.organisation.casefold()):
                start = len(rows)
                added = 0
                for c, path in s.pages.values():
                    html, = sources[path].execute(
                        "SELECT rendered_html FROM captures WHERE run_id=? AND requested_url=? AND captured_at=?",
                        (c.run_id, c.requested_url, c.captured_at)).fetchone()
                    image = copy_screenshot(c.screenshot, path, dest)
                    if not html or not image:
                        raise ValueError(f"Evidence missing for {c.requested_url}")
                    db.execute("INSERT INTO provenance VALUES (?,?,?)", (c.requested_url, c.run_id, str(path)))
                    save(db, replace(c, run_id="combined", screenshot=image, rendered_html=html))
                    rows.append(report_row(c, metadata, image))
                    added += path == new_db
                group = rows[start:]
                assessment = site_assessment(group)
                n = len(group)
                reason = "Complete" if n == GOAL else progress.get(host, {}).get("reason", "No further eligible pages")
                if host in reviews and reviews[host][0] == reason:
                    reason = reviews[host][1]
                if n < GOAL and reason == "complete":
                    reason = "Duplicate pages excluded"
                counts.append(dict(website=s.site.organisation, host=host, site_id=s.site.site_id, sector=s.site.sector,
                    market=s.site.market, retained=n-added, new_pages=added, pages=n, remaining=GOAL-n,
                    attempts=by_site[s.site.site_id], outcome=reason, axe_pages=assessment["axe_pages"],
                    structural_pages=sum(all(getattr(r.capture,k) is not None for k in STRUCTURAL_METRICS) for r in group),
                    readability_pages=assessment["readability_pages"], complete_score_pages=assessment["complete_pages"],
                    navigation_comparisons=assessment["navigation"]["comparisons"], first_row=start+1))
                excluded.extend(dict(host=host, url=u, reason=why) for u,why in s.excluded)
        write_registry(list(metadata.values()), dest / "registry.csv")
        write_csv(dest / "results.csv", rows)
        table_csv(dest / "sites.csv", counts)
        full = {item["site_id"] for item in counts if item["remaining"] == 0}
        write_csv(dest / "ten-pages-per-site.csv", [row for row in rows if row.key in full])
        gaps = sorted((item for item in counts if item["remaining"]), key=lambda item: (item["remaining"], item["website"]))
        table_csv(dest / "remaining.csv", gaps, counts[0].keys())
        if attempts:
            table_csv(dest / "attempts.csv", attempts)
        table_csv(dest / "excluded.csv", excluded, ("host", "url", "reason"))
        (dest / "index.html").write_text(summary_html(counts), encoding="utf-8")
        (dest / "pages.html").write_text(render_report(rows, "combined", selected_pages=True), encoding="utf-8")
        dest.rename(destination)
