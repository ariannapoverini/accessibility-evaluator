import sqlite3
from contextlib import closing, contextmanager
from dataclasses import asdict

from .capture import METRIC_COLUMNS


SCHEMA = """
CREATE TABLE IF NOT EXISTS captures (
    run_id TEXT NOT NULL,
    requested_url TEXT NOT NULL,
    captured_at TEXT NOT NULL,
    wait_seconds REAL NOT NULL,
    timeout_seconds REAL NOT NULL,
    site_id TEXT,
    depth INTEGER,
    parent_url TEXT,
    browser_version TEXT,
    status TEXT NOT NULL,
    error TEXT,
    final_url TEXT,
    http_status INTEGER,
    redirected INTEGER NOT NULL,
    redirect_chain TEXT NOT NULL,
    title TEXT,
    language TEXT,
    consent_banner INTEGER,
    missing_text INTEGER,
    rendered_html TEXT,
    main_text TEXT,
    main_text_source TEXT,
    main_word_count INTEGER,
    max_dom_depth INTEGER,
    visible_element_count INTEGER,
    visible_word_count INTEGER,
    actionable_element_count INTEGER,
    static_text_node_count INTEGER,
    screenshot TEXT,
    readability_json TEXT,
    axe_json TEXT,
    navigation_json TEXT,
    shadow_json TEXT,
    PRIMARY KEY (run_id, requested_url)
);
"""


@contextmanager
def open_db(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=15, autocommit=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute(SCHEMA)
        if set(METRIC_COLUMNS) - capture_columns(db):
            db.execute("BEGIN IMMEDIATE")
            try:
                for column in (name for name in METRIC_COLUMNS if name not in capture_columns(db)):
                    db.execute(f"ALTER TABLE captures ADD COLUMN {column} TEXT")
            except sqlite3.Error:
                db.execute("ROLLBACK")
                raise
            db.execute("COMMIT")
        yield db


def capture_columns(db):
    return {row["name"] for row in db.execute("PRAGMA table_info(captures)")}


def save(db, capture):
    fields = asdict(capture)
    columns = ", ".join(fields)
    parameters = ", ".join(f":{name}" for name in fields)
    updates = ", ".join(f"{name}=excluded.{name}" for name in fields if name not in {"run_id", "requested_url"})
    db.execute(
        f"INSERT INTO captures ({columns}) VALUES ({parameters}) "
        f"ON CONFLICT (run_id, requested_url) DO UPDATE SET {updates}",
        fields,
    )
