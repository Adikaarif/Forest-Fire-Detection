import sqlite3
from pathlib import Path

from backend.app.core.config import get_settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS detection_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    class_name TEXT NOT NULL,
    first_seen_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    max_confidence REAL NOT NULL,
    detection_count INTEGER NOT NULL DEFAULT 1,
    source TEXT NOT NULL DEFAULT 'webcam',
    review_status TEXT NOT NULL DEFAULT 'unreviewed',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_events_last_seen ON detection_events(class_name, last_seen_at);
CREATE INDEX IF NOT EXISTS idx_events_recent ON detection_events(last_seen_at, id);
"""

# Migration additive: database lama tetap utuh. Kolom baru nullable agar event lama valid.
EVENT_COLUMNS = {
    "original_snapshot_path": "TEXT",
    "annotated_snapshot_path": "TEXT",
    "snapshot_timestamp": "TEXT",
    "snapshot_status": "TEXT NOT NULL DEFAULT 'unavailable'",
    "snapshot_detections": "TEXT",
    "snapshot_object_count": "INTEGER",
    "reviewed_at": "TEXT",
    "review_note": "TEXT",
}


def db_path() -> Path:
    return get_settings().database_path


def connect() -> sqlite3.Connection:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)
        existing = {row["name"] for row in conn.execute("PRAGMA table_info(detection_events)")}
        for name, definition in EVENT_COLUMNS.items():
            if name not in existing:
                conn.execute(f"ALTER TABLE detection_events ADD COLUMN {name} {definition}")
