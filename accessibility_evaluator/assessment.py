import json
from collections import Counter
from itertools import combinations
from statistics import harmonic_mean, median

from .axe import AXE_METRICS
from .capture import STRUCTURAL_METRICS
from .readability import READABILITY_METRICS


MEDIAN_METRICS = (*STRUCTURAL_METRICS, *READABILITY_METRICS, *AXE_METRICS)
GRADE_LIMIT = 8
SCORE_METHOD = "cohort-harmonic-v1"
SCORE_DOMAINS = {
    "structure": STRUCTURAL_METRICS,
    "readability": ("flesch_kincaid_grade", "gunning_fog"),
    "wcag": ("axe_failure_rate",),
}
SCORE_INPUTS = tuple(metric for domain in SCORE_DOMAINS.values() for metric in domain)


def metric_medians(records, metrics=MEDIAN_METRICS):
    records = list(records)
    medians = {}
    for metric in metrics:
        values = [record[metric] for record in records if record[metric] is not None]
        medians[metric] = median(values) if values else None
    return medians


def measurements(capture):
    return {name: getattr(capture, name) for name in STRUCTURAL_METRICS} | capture.analysis_metrics()


def page_values(rows):
    seen = set()
    data = []
    for row in rows:
        capture = row.capture
        if row.outcome != "ok":
            continue
        url = capture.final_url or capture.requested_url
        if url in seen:
            continue
        seen.add(url)
        data.append((capture, measurements(capture)))
    return data


def unique_landmarks(capture):
    landmarks = json.loads(capture.navigation_json)
    keys = [(item["region"], item["label"]) for item in landmarks]
    frequency = Counter(keys)
    return {key: item["links"] for key, item in zip(keys, landmarks) if frequency[key] == 1}


def navigation_assessment(captures):
    pages = [(capture, unique_landmarks(capture)) for capture in captures if capture.navigation_json is not None]
    checks = []
    for (first, first_nav), (second, second_nav) in combinations(pages, 2):
        first_language = (first.language or "").lower().split("-")[0]
        second_language = (second.language or "").lower().split("-")[0]
        if first_language != second_language:
            continue
        for region, label in sorted(first_nav.keys() & second_nav.keys()):
            key = (region, label)
            shared = set(first_nav[key]) & set(second_nav[key])
            if len(shared) < 2:
                continue
            first_order = [url for url in first_nav[key] if url in shared]
            second_order = [url for url in second_nav[key] if url in shared]
            checks.append({"region": region, "label": label, "first_url": first.requested_url,
                           "second_url": second.requested_url, "first_order": first_order,
                           "second_order": second_order, "reordered": first_order != second_order})
    return {"pages_with_evidence": len(pages), "comparisons": len(checks),
            "reordered": sum(check["reordered"] for check in checks) if checks else None, "checks": checks}


def site_assessment(rows):
    pages = page_values(rows)
    data = [values for _, values in pages]
    complete = [values for values in data if all(values[metric] is not None for metric in SCORE_INPUTS)]
    grades = [values["flesch_kincaid_grade"] for values in data if values["flesch_kincaid_grade"] is not None]
    paired = [values for values in data if values["flesch_kincaid_grade"] is not None]
    return {
        "medians": metric_medians(data),
        "readability_pages": len(grades), "axe_pages": sum(values["axe_status"] == "ok" for values in data),
        "grade_above_eight_rate": sum(grade > GRADE_LIMIT for grade in grades) / len(grades) if grades else None,
        "paired_structure": metric_medians(paired, STRUCTURAL_METRICS),
        "complete_pages": len(complete), "score_inputs": metric_medians(complete, SCORE_INPUTS),
        "navigation": navigation_assessment(capture for capture, _ in pages),
    }


def score_cohort(sites):
    eligible = [site for site in sites if site["complete_pages"]]
    for site in sites:
        site["cognitive_efficiency"] = None
        site["score_domains"] = None
    if len(eligible) < 2:
        return

    rankings = {}
    for metric in SCORE_INPUTS:
        # A midrank gives ties the same score and keeps scores away from zero.
        values = sorted(site["score_inputs"][metric] for site in eligible)
        offset = 0
        scores = {}
        for value, count in Counter(values).items():
            scores[value] = 100 * (1 - (offset + count / 2) / len(values))
            offset += count
        rankings[metric] = scores
    for site in eligible:
        domains = {
            name: sum(rankings[metric][site["score_inputs"][metric]] for metric in metrics) / len(metrics)
            for name, metrics in SCORE_DOMAINS.items()
        }
        site["score_domains"] = domains
        site["cognitive_efficiency"] = harmonic_mean(domains.values())
