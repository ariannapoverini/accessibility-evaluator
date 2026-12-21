import json
from functools import lru_cache
from pathlib import Path

from playwright.sync_api import Error

from .browser import error_message, evaluate_result


ROOT = Path(__file__).resolve().parent.parent
RULESET = "cognitive-wcag21-v1"
INPUT_RULES = ("aria-input-field-name", "aria-toggle-field-name", "autocomplete-valid",
               "form-field-multiple-labels", "input-button-name", "input-image-alt", "label", "select-name")
RULES = INPUT_RULES + ("button-name", "bypass", "document-title", "html-has-lang", "html-lang-valid",
                       "label-content-name-mismatch", "link-name", "valid-lang")
AXE_METRICS = ("axe_failed_rules", "axe_affected_nodes", "axe_incomplete_rules",
               "axe_failure_rate", "axe_input_failed_rules")


@lru_cache(maxsize=1)
def local_script():
    version = json.loads((ROOT / "package.json").read_text())["dependencies"]["axe-core"]
    source = (ROOT / "node_modules" / "axe-core" / "axe.min.js").read_text(encoding="utf-8")
    runner = Path(__file__).with_name("axe_runner.js").read_text(encoding="utf-8")
    return version, runner.replace("/* AXE_SOURCE */", source, 1)


def audit_page(page, page_url):
    result = {"ruleset": RULESET}
    try:
        version, script = local_script()
    except OSError:
        return result | {"status": "unavailable", "error": "Install axe-core with npm ci."}
    try:
        audit = evaluate_result(page, script, [list(RULES), version, page_url])
    except Error as error:
        return result | {"status": "error", "version": version, "error": error_message(error)[:300]}
    return result | audit


def axe_metrics(audit):
    if audit.get("status") != "ok":
        return dict.fromkeys(AXE_METRICS)
    violations = audit["violations"]
    assessed = len(violations) + len(audit["passes"])
    return {
        "axe_failed_rules": len(violations),
        "axe_affected_nodes": sum(len(rule["nodes"]) for rule in violations),
        "axe_incomplete_rules": len(audit["incomplete"]),
        "axe_failure_rate": len(violations) / assessed if assessed else None,
        "axe_input_failed_rules": sum(rule["id"] in INPUT_RULES for rule in violations),
    }
