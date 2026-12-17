from datetime import datetime, timezone

from backend.app.database.connection import connect

REVIEW_STATUSES = {"unreviewed", "confirmed", "false_positive"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def latest_event(class_name: str, source: str) -> dict | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT id, last_seen_at, snapshot_status FROM detection_events WHERE class_name = ? AND source = ? "
            "ORDER BY last_seen_at DESC LIMIT 1",
            (class_name, source),
        ).fetchone()
    return dict(row) if row else None


def event_by_id(event_id: int) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM detection_events WHERE id = ?", (event_id,)).fetchone()
    return dict(row) if row else None


def insert_event(class_name: str, confidence: float, source: str, seen_at: str) -> int:
    now = _now()
    with connect() as conn:
        cursor = conn.execute(
            "INSERT INTO detection_events (class_name, first_seen_at, last_seen_at, "
            "max_confidence, detection_count, source, review_status, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, 1, ?, 'unreviewed', ?, ?)",
            (class_name, seen_at, seen_at, confidence, source, now, now),
        )
        return int(cursor.lastrowid)


def update_event(event_id: int, seen_at: str, confidence: float, source: str) -> None:
    with connect() as conn:
        conn.execute(
            "UPDATE detection_events SET last_seen_at = ?, "
            "max_confidence = MAX(max_confidence, ?), "
            "detection_count = detection_count + 1, source = ?, updated_at = ? "
            "WHERE id = ?",
            (seen_at, confidence, source, _now(), event_id),
        )


def set_snapshot(event_id: int, snapshot: dict) -> None:
    fields = ", ".join(f"{key} = ?" for key in snapshot)
    with connect() as conn:
        conn.execute(
            f"UPDATE detection_events SET {fields}, updated_at = ? WHERE id = ?",
            [*snapshot.values(), _now(), event_id],
        )


def clear_snapshot(event_id: int) -> dict | None:
    with connect() as conn:
        conn.execute(
            "UPDATE detection_events SET original_snapshot_path = NULL, annotated_snapshot_path = NULL, "
            "snapshot_timestamp = NULL, snapshot_detections = NULL, snapshot_object_count = NULL, "
            "snapshot_status = 'deleted', updated_at = ? WHERE id = ?",
            (_now(), event_id),
        )
    return event_by_id(event_id)


def event_summary() -> dict:
    with connect() as conn:
        counts = conn.execute(
            "SELECT COUNT(*) AS total, COUNT(*) FILTER (WHERE class_name = 'fire') AS fire, "
            "COUNT(*) FILTER (WHERE class_name = 'smoke') AS smoke, "
            "COUNT(*) FILTER (WHERE review_status = 'unreviewed') AS pending FROM detection_events"
        ).fetchone()
        recent = conn.execute(
            "SELECT class_name, review_status, max_confidence FROM detection_events "
            "ORDER BY last_seen_at DESC, id DESC LIMIT 50"
        ).fetchall()
    return {"counts": dict(counts), "recent": [dict(row) for row in recent]}


def list_events(
    limit: int = 50,
    class_name: str | None = None,
    review_status: str | None = None,
    from_date: str | None = None,
    to_date: str | None = None,
    offset: int = 0,
) -> list[dict]:
    query = "SELECT * FROM detection_events WHERE 1 = 1"
    params: list[object] = []
    if class_name:
        query += " AND class_name = ?"
        params.append(class_name)
    if review_status:
        query += " AND review_status = ?"
        params.append(review_status)
    if from_date:
        query += " AND last_seen_at >= ?"
        params.append(from_date)
    if to_date:
        query += " AND last_seen_at <= ?"
        params.append(to_date)
    query += " ORDER BY last_seen_at DESC, id DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])

    with connect() as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(row) for row in rows]


def set_review_status(event_id: int, status: str, review_note: str | None = None) -> dict | None:
    with connect() as conn:
        conn.execute(
            "UPDATE detection_events SET review_status = ?, review_note = ?, reviewed_at = ?, "
            "updated_at = ? WHERE id = ?",
            (status, review_note, _now(), _now(), event_id),
        )
    return event_by_id(event_id)


def get_settings_values() -> dict[str, str]:
    with connect() as conn:
        return dict(conn.execute("SELECT key, value FROM app_settings"))


def set_settings_values(values: dict) -> None:
    with connect() as conn:
        conn.executemany(
            "INSERT INTO app_settings (key, value, updated_at) VALUES (?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
            [(key, str(value).lower(), _now()) for key, value in values.items()],
        )
