import json
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing

from .assessment import GRADE_LIMIT, MEDIAN_METRICS, SCORE_METHOD, score_cohort, site_assessment
from .capture import STRUCTURAL_METRICS
from .pilot import Site
from .report import ReportRow, csv_value, export_csv, query_captures, site_metadata, website_key


BENCHMARK = {
    "citation": "Sonowal, Kuppusamy and Balaji (2025), section 5.1 and figures 5–6",
    "doi": "https://doi.org/10.17411/jacces.v15i2.568",
    "sites": 32,
    "published_means": {"accessibility_error": 298.87, "readability": 49.22, "ameew": 63.89},
    "comparable": False,
    "reason": ("The reference uses AChecker, a different readability aggregate, and its AMEEW scale. "
               "The study uses axe-core, explicit English text metrics, and cohort-relative structural, "
               "readability, and audit domain scores. The published means give methodological context."),
}
SUPPORTED_SECTORS = ("government", "commerce")
RESAMPLES = 9999
RNG_SEED = 28


def load_study_rows(db_path, run_id, registries):
    sites = site_metadata(registries)
    by_host = {website_key(site.seed_url): site for site in sites.values()}
    with closing(sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        if db.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name='dashboard_runs'").fetchone():
            job = db.execute("SELECT state, targets FROM dashboard_runs WHERE run_id=?", (run_id,)).fetchone()
            if job:
                if job["state"] in {"running", "stopping"}:
                    raise ValueError("Wait until the crawl finishes before analysing it.")
                sites.update((site["site_id"], Site(**site)) for site in json.loads(job["targets"]))
        captures = query_captures(db, "WHERE c.run_id = ?", (run_id,))
    if not captures:
        raise ValueError(f"No captures found for run {run_id!r}.")

    rows = []
    for capture in captures:
        key = website_key(capture.requested_url)
        site = sites.get(capture.site_id)
        if not site or not site.sector:
            site = by_host.get(key) or site
        rows.append(ReportRow(capture, key, site.organisation if site else key, site.sector if site else "",
                              site.market if site else "", capture.screenshot))
    return rows


def study_sites(rows):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row.key].append(row)
    results = []
    for key, group in sorted(grouped.items()):
        first = group[0]
        results.append(site_assessment(group) | {
            "website": key, "site": first.site, "sector": first.sector, "market": first.market,
            "pages_attempted": len(group), "usable_pages": sum(row.outcome == "ok" for row in group),
            **Counter(f"depth_{row.capture.depth}_attempted" for row in group),
            **Counter(f"depth_{row.capture.depth}_usable" for row in group if row.outcome == "ok"),
        })
    score_cohort([site for site in results if site["sector"] in SUPPORTED_SECTORS])
    for site in results:
        site.setdefault("cognitive_efficiency", None)
        site.setdefault("score_domains", None)
    return results


def site_record(site):
    return {
        "website": site["website"], "site": site["site"], "sector": site["sector"], "market": site["market"],
        "pages_attempted": site["pages_attempted"], "usable_pages": site["usable_pages"],
        **{f"depth_{depth}_{metric}": site.get(f"depth_{depth}_{metric}", 0)
           for depth in range(3) for metric in ("attempted", "usable")},
        "readability_pages": site["readability_pages"], "axe_pages": site["axe_pages"],
        "grade_above_eight_rate": site["grade_above_eight_rate"],
        "complete_pages": site["complete_pages"], "cognitive_efficiency": site["cognitive_efficiency"],
        **{f"score_{domain}": (site["score_domains"] or {}).get(domain)
           for domain in ("structure", "readability", "wcag")},
        "navigation_comparisons": site["navigation"]["comparisons"],
        "navigation_reordered": site["navigation"]["reordered"],
        **{f"median_{metric}": site["medians"][metric] for metric in MEDIAN_METRICS},
        **{f"paired_{metric}": site["paired_structure"][metric] for metric in STRUCTURAL_METRICS},
    }


def mann_whitney(a, b):
    import numpy as np
    from scipy.stats import PermutationMethod, mannwhitneyu

    summary = {"government_n": len(a), "commerce_n": len(b)}
    if min(len(a), len(b)) < 2:
        return summary | {"status": "insufficient_sites", "u": None, "p": None, "rank_biserial": None}
    pooled = set(a) | set(b)
    if min(len(a), len(b)) <= 8 and len(pooled) < len(a) + len(b):
        label = "permutation"
        method = PermutationMethod(n_resamples=RESAMPLES, rng=np.random.default_rng(RNG_SEED))
    else:
        label = method = "exact" if min(len(a), len(b)) <= 8 else "asymptotic"
    result = mannwhitneyu(a, b, alternative="two-sided", method=method)
    return summary | {"status": "ok", "method": label, "u": float(result.statistic), "p": float(result.pvalue),
                      "rank_biserial": float(2 * result.statistic / (len(a) * len(b)) - 1)}


def spearman(a, b):
    import numpy as np
    from scipy.stats import permutation_test, rankdata, spearmanr

    count = len(a)
    if count < 3 or len(set(a)) == 1 or len(set(b)) == 1:
        status = "insufficient_sites" if count < 3 else "constant_input"
        return {"status": status, "n": count, "rho": None, "p": None}
    rho = float(spearmanr(a, b).statistic)
    rank_x, rank_y = rankdata(a), rankdata(b)
    rank_x -= rank_x.mean()
    rank_y -= rank_y.mean()
    denominator = np.linalg.norm(rank_x) * np.linalg.norm(rank_y)

    def statistic(ranks, axis):
        return np.sum(ranks * rank_y, axis=axis) / denominator

    test = permutation_test((rank_x,), statistic, permutation_type="pairings", n_resamples=RESAMPLES,
                            rng=np.random.default_rng(RNG_SEED), batch=256)
    return {"status": "ok", "n": count, "rho": rho, "p": float(test.pvalue), "method": "permutation"}


def study_statistics(frame):
    comparisons = {}
    for metric in STRUCTURAL_METRICS:
        column = f"median_{metric}"
        government, commerce = [frame.loc[frame["sector"] == sector, column].dropna().tolist()
                                for sector in SUPPORTED_SECTORS]
        comparisons[metric] = mann_whitney(government, commerce)

    associations = {}
    for structure in STRUCTURAL_METRICS:
        for text in ("median_flesch_kincaid_grade", "median_gunning_fog", "grade_above_eight_rate"):
            pairs = frame[[f"paired_{structure}", text]].dropna()
            associations[f"{structure}:{text}"] = spearman(pairs.iloc[:, 0].tolist(), pairs.iloc[:, 1].tolist())
    return comparisons, associations


def describe_cohort(frame):
    descriptors = {}
    for sector in SUPPORTED_SECTORS:
        subset = frame[frame["sector"] == sector]
        descriptors[sector] = {
            "attempted_sites": len(subset),
            "usable_sites": int((subset["usable_pages"] > 0).sum()),
            "pages_attempted": int(subset["pages_attempted"].sum()),
            "usable_pages": int(subset["usable_pages"].sum()),
            "metrics": {},
        }
        for metric in (*[f"median_{metric}" for metric in MEDIAN_METRICS], "cognitive_efficiency"):
            values = subset[metric].dropna()
            descriptors[sector]["metrics"][metric] = {
                "n": len(values), "mean": float(values.mean()) if len(values) else None,
                "median": float(values.median()) if len(values) else None,
                "sd": float(values.std()) if len(values) > 1 else None,
            }
    return descriptors


def analyse_run(db_path, run_id, output, registries):
    import pandas as pd

    rows = load_study_rows(db_path, run_id, registries)
    sites = study_sites(rows)
    frame = pd.DataFrame(site_record(site) for site in sites)
    classified = frame[frame["sector"].isin(SUPPORTED_SECTORS)]
    comparisons, associations = study_statistics(classified)
    settings = {
        "browser_versions": sorted({row.capture.browser_version for row in rows if row.capture.browser_version}),
        "render_wait_seconds": sorted({row.capture.wait_seconds for row in rows}),
        "timeout_seconds": sorted({row.capture.timeout_seconds for row in rows}),
        "axe_versions": sorted({value for row in rows if (value := row.capture.analysis_metrics()["axe_version"])}),
        "readability_models": sorted({value for row in rows
                                      if (value := row.capture.analysis_metrics()["readability_model"])}),
    }
    stats = {
        "run_id": run_id, "unit": "website", "settings": settings, "alpha": 0.05, "p_values": "unadjusted",
        "readability_threshold_grade": GRADE_LIMIT, "score_method": SCORE_METHOD,
        "by_sector": describe_cohort(frame), "unclassified_sites": len(frame) - len(classified),
        "mann_whitney": comparisons, "spearman": associations, "benchmark": BENCHMARK,
    }
    output.mkdir(parents=True, exist_ok=True)
    with (output / "pages.csv").open("w", newline="", encoding="utf-8") as stream:
        export_csv(stream, rows)
    for column in ("website", "site", "sector", "market"):
        frame[column] = frame[column].map(csv_value)
    frame.to_csv(output / "sites.csv", index=False)
    (output / "statistics.json").write_text(json.dumps(stats, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    navigation = {site["website"]: site["navigation"] for site in sites}
    (output / "navigation.json").write_text(json.dumps(navigation, indent=2) + "\n", encoding="utf-8")
    return [output / name for name in ("pages.csv", "sites.csv", "statistics.json", "navigation.json")]
