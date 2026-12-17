import time
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import ROOT_DIR, get_settings
from backend.app.database import repository
from backend.app.database.connection import init_db
from backend.app.main import app
from backend.app.schemas.detection import BBox, Detection
from backend.app.services.event_service import EventService
from backend.app.services import evidence_service


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    get_settings.cache_clear()
    init_db()
    EventService._candidates.clear()
    EventService._timers.clear()
    yield
    for timer in EventService._timers.values():
        timer.cancel()
    EventService._candidates.clear()
    EventService._timers.clear()
    get_settings.cache_clear()


@pytest.fixture
def snapshots(tmp_path, monkeypatch):
    monkeypatch.setattr(evidence_service, "SNAPSHOTS_DIR", tmp_path / "detection_snapshots")
    return tmp_path / "detection_snapshots"


def frame() -> bytes:
    image = np.full((80, 120, 3), 220, dtype=np.uint8)
    ok, encoded = cv2.imencode(".jpg", image)
    assert ok
    return encoded.tobytes()


def detection(name="fire", confidence=0.8) -> Detection:
    return Detection(
        class_id=0 if name == "fire" else 1,
        class_name=name,
        confidence=confidence,
        bbox=BBox(x_min=0.1, y_min=0.1, x_max=0.7, y_max=0.8),
    )


def test_best_frame_saves_original_and_annotated_once(snapshots):
    service = EventService(window_seconds=0.05)
    service.record([detection("fire", 0.6)], image_bytes=frame())
    event = repository.list_events()[0]
    service.record([detection("fire", 0.9), detection("smoke", 0.7)], image_bytes=frame())
    time.sleep(0.15)

    event = repository.event_by_id(event["id"])
    assert event["snapshot_status"] == "available"
    assert event["snapshot_object_count"] == 2
    original = evidence_service.resolve_snapshot(event["original_snapshot_path"])
    annotated = evidence_service.resolve_snapshot(event["annotated_snapshot_path"])
    assert original and annotated and original.exists() and annotated.exists()
    assert not np.array_equal(cv2.imread(str(original)), cv2.imread(str(annotated)))


def test_old_event_has_evidence_unavailable():
    event_id = repository.insert_event("smoke", 0.8, "webcam", "2026-01-01T00:00:00+00:00")
    event = repository.event_by_id(event_id)
    assert event["snapshot_status"] == "unavailable"
    assert event["original_snapshot_path"] is None


def test_repeated_frames_extend_the_existing_timer(snapshots):
    service = EventService(window_seconds=10)
    event_id, = service.record([detection()], image_bytes=frame())
    timer = service._timers[event_id]
    deadline = service._candidates[event_id]["deadline"]
    service.record([detection(confidence=0.95)], image_bytes=frame())
    assert service._timers[event_id] is timer
    assert service._candidates[event_id]["deadline"] >= deadline
    service._finish(event_id, timed=True)
    assert event_id in service._candidates
    service.flush_pending()
    assert repository.event_by_id(event_id)["snapshot_status"] == "available"


def test_evidence_endpoints_review_and_delete(snapshots):
    service = EventService(window_seconds=0.05)
    service.record([detection()], image_bytes=frame())
    time.sleep(0.15)
    event = repository.list_events()[0]
    client = TestClient(app)

    assert client.get(f"/api/v1/events/{event['id']}/snapshot/original").status_code == 200
    reviewed = client.patch(
        f"/api/v1/events/{event['id']}",
        json={"review_status": "false_positive", "review_note": "pantulan cahaya"},
    )
    assert reviewed.status_code == 200
    assert reviewed.json()["review_note"] == "pantulan cahaya"
    assert reviewed.json()["reviewed_at"]
    deleted = client.delete(f"/api/v1/events/{event['id']}/snapshot")
    assert deleted.status_code == 200
    assert deleted.json()["snapshot_status"] == "deleted"
    assert client.get(f"/api/v1/events/{event['id']}/snapshot/original").status_code == 404


def test_export_contains_metadata_and_images(snapshots):
    service = EventService(window_seconds=0.05)
    service.record([detection()], image_bytes=frame())
    time.sleep(0.15)
    event = repository.list_events()[0]
    client = TestClient(app)
    assert client.get(f"/api/v1/events/export?ids={event['id']}").status_code == 422
    client.patch(f"/api/v1/events/{event['id']}", json={"review_status": "confirmed"})
    response = client.get(f"/api/v1/events/export?ids={event['id']}")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/zip")
    assert len(response.content) > 100
