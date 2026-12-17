from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import get_settings
from backend.app.database import repository
from backend.app.database.connection import init_db
from backend.app.main import app
from backend.app.schemas.detection import BBox, Detection
from backend.app.services import settings_service
from backend.app.services.event_service import EventService


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    get_settings.cache_clear()
    init_db()
    yield
    get_settings.cache_clear()


def detection(class_name="fire", confidence=0.8) -> Detection:
    return Detection(
        class_id=0 if class_name == "fire" else 1,
        class_name=class_name,
        confidence=confidence,
        bbox=BBox(x_min=0.1, y_min=0.1, x_max=0.5, y_max=0.5),
    )


def test_repeated_detection_merges_into_one_event():
    service = EventService(window_seconds=10)

    service.record([detection("fire", 0.7)])
    service.record([detection("fire", 0.9)])

    events = repository.list_events()
    assert len(events) == 1
    assert events[0]["detection_count"] == 2
    assert events[0]["max_confidence"] == 0.9


def test_detection_outside_window_creates_new_event():
    service = EventService(window_seconds=10)
    service.record([detection("fire")])

    old = (datetime.now(timezone.utc) - timedelta(seconds=30)).isoformat()
    with repository.connect() as conn:
        conn.execute("UPDATE detection_events SET last_seen_at = ?", (old,))

    service.record([detection("fire")])

    assert len(repository.list_events()) == 2


def test_fire_and_smoke_never_merged():
    EventService().record([detection("fire"), detection("smoke")])

    names = {event["class_name"] for event in repository.list_events()}
    assert names == {"fire", "smoke"}


def test_no_detections_writes_nothing():
    assert EventService().record([]) == []
    assert repository.list_events() == []


def test_one_observation_per_frame_and_class_separate_sources():
    service = EventService()
    service.record([detection(confidence=0.6), detection(confidence=0.9)])
    service.record([detection()], "image_test")
    service.record([detection()])
    webcam, image = repository.list_events()
    assert webcam["detection_count"] == 2 and webcam["max_confidence"] == 0.9
    assert image["source"] == "image_test" and image["detection_count"] == 1
    assert repository.list_events(limit=1, offset=1) == [image]


def test_summary_counts_whole_history_without_all_the_snapshots():
    with repository.connect() as conn:
        conn.executemany(
            "INSERT INTO detection_events (class_name, first_seen_at, last_seen_at, max_confidence, "
            "created_at, updated_at) VALUES (?, '2026-01-01', '2026-01-01', 0.6, '2026-01-01', '2026-01-01')",
            [("fire",)] * 100 + [("smoke",)],
        )
    repository.set_review_status(1, "confirmed")
    body = TestClient(app).get("/api/v1/events/summary").json()
    assert body["counts"] == {"total": 101, "fire": 100, "smoke": 1, "pending": 100}
    assert len(body["events"]) == 5 and body["events"][0]["id"] == 101
    assert len(body["recent"]) == 50 and "snapshot_detections" not in body["recent"][0]


def test_events_endpoint_filters_and_review():
    service = EventService(window_seconds=10)
    service.record([detection("fire"), detection("smoke")])
    client = TestClient(app)

    everything = client.get("/api/v1/events")
    assert everything.status_code == 200
    assert len(everything.json()["events"]) == 2

    fire_only = client.get("/api/v1/events", params={"class_name": "fire"})
    assert [e["class_name"] for e in fire_only.json()["events"]] == ["fire"]

    event_id = everything.json()["events"][0]["id"]
    patched = client.patch(
        f"/api/v1/events/{event_id}", json={"review_status": "false_positive"}
    )
    assert patched.status_code == 200
    assert patched.json()["review_status"] == "false_positive"

    filtered = client.get(
        "/api/v1/events", params={"review_status": "false_positive"}
    )
    assert [e["id"] for e in filtered.json()["events"]] == [event_id]


def test_invalid_review_status_rejected():
    EventService().record([detection("fire")])
    event_id = repository.list_events()[0]["id"]
    client = TestClient(app)

    response = client.patch(
        f"/api/v1/events/{event_id}", json={"review_status": "maybe"}
    )

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "INVALID_REVIEW_STATUS"


def test_unknown_event_returns_404():
    response = TestClient(app).patch(
        "/api/v1/events/999", json={"review_status": "confirmed"}
    )

    assert response.status_code == 404


def test_settings_defaults_and_update_persist():
    client = TestClient(app)

    initial = client.get("/api/v1/settings").json()
    assert initial["confidence_threshold"] == 0.25
    assert initial["frame_interval_ms"] == 500
    assert initial["max_frame_width"] == 640

    updated = client.put(
        "/api/v1/settings",
        json={"confidence_threshold": 0.4, "frame_interval_ms": 750},
    )
    assert updated.status_code == 200
    assert updated.json()["confidence_threshold"] == 0.4
    assert updated.json()["frame_interval_ms"] == 750
    assert updated.json()["max_frame_width"] == 640

    # nilai tersimpan dan terbaca ulang dari SQLite
    assert client.get("/api/v1/settings").json()["confidence_threshold"] == 0.4


@pytest.mark.parametrize(
    "payload",
    [
        {"confidence_threshold": 0.99},
        {"confidence_threshold": 0.0},
        {"frame_interval_ms": 50},
        {"max_frame_width": 4000},
    ],
)
def test_invalid_settings_rejected(payload):
    response = TestClient(app).put("/api/v1/settings", json=payload)

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "INVALID_SETTING"


def test_settings_validation_rejects_nan():
    with pytest.raises(ValueError):
        settings_service.validate({"confidence_threshold": float("nan")})
