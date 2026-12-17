import io

import cv2
import numpy as np
import pytest
import supervision as sv
from fastapi.testclient import TestClient

from backend.app.core.config import Settings, get_settings
from backend.app.database.connection import init_db
from backend.app.main import app
from backend.app.services import inference_service as inf
from backend.app.services import model_service as ms
from backend.app.services.event_service import EventService
from backend.app.services import evidence_service
from backend.app.services.inference_service import InferenceService

ok, encoded = cv2.imencode(".jpg", np.zeros((280, 160, 3), dtype=np.uint8))
assert ok
IMAGE_BYTES = encoded.tobytes()


def make_settings(**overrides) -> Settings:
    values = dict(
        api_key="test-secret-key",
        model_id="project-slug/1",
        host="127.0.0.1",
        port=8000,
        confidence=0.25,
        frame_interval_ms=500,
        max_frame_width=640,
        max_upload_size_mb=10,
        database_path=ROOT / "storage" / "test.db",
        cors_origins=["http://localhost:5173"],
    )
    values.update(overrides)
    return Settings(**values)


class FakeResult:
    def __init__(self, detections):
        self._detections = detections

    def to_supervision(self):
        return self._detections


class FakeModel:
    class_names = ["fire", "smoke"]

    def __init__(self, detections):
        self._detections = detections
        self.calls = 0

    def __call__(self, image, confidence):
        self.calls += 1
        self.threshold = confidence
        return [FakeResult(self._detections)]


def fake_detections() -> sv.Detections:
    return sv.Detections(
        xyxy=np.array([[10.0, 20.0, 110.0, 220.0], [0.0, 0.0, 50.0, 50.0]]),
        class_id=np.array([0, 1]),
        confidence=np.array([0.9, 0.1]),
    )


def build_service(detections=None, settings=None) -> InferenceService:
    settings = settings or make_settings()
    service = ms.ModelService(settings)
    service._model = FakeModel(
        fake_detections() if detections is None else detections
    )
    return InferenceService(service, settings)


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(evidence_service, "SNAPSHOTS_DIR", tmp_path / "evidence")
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    get_settings.cache_clear()
    init_db()
    yield
    EventService.flush_pending()
    get_settings.cache_clear()


@pytest.fixture
def client():
    service = build_service()
    app.dependency_overrides[ms.get_model_service] = lambda: service._model_service
    app.dependency_overrides[inf.get_inference_service] = lambda: service
    yield TestClient(app)
    app.dependency_overrides.clear()


def post_image(client, image_bytes: bytes, content_type="image/jpeg", **params):
    return client.post(
        "/api/v1/detections/frame",
        files={"file": ("frame.jpg", image_bytes, content_type)},
        params=params,
    )


def test_detect_returns_normalized_bbox(client):
    response = post_image(client, IMAGE_BYTES)

    assert response.status_code == 200
    body = response.json()
    assert body["image"]["width"] > 0
    assert body["inference_ms"] >= 0
    assert len(body["detections"]) == 1  # 0.1 difilter oleh threshold 0.25

    detection = body["detections"][0]
    assert detection["class_name"] == "fire"
    assert detection["confidence"] == 0.9
    for key, value in detection["bbox"].items():
        assert 0.0 <= value <= 1.0, key
    assert detection["bbox"]["x_min"] < detection["bbox"]["x_max"]


def test_threshold_query_filters():
    service = build_service()
    response = service.detect(IMAGE_BYTES, confidence_threshold=0.05)

    assert len(response.detections) == 2
    assert service._model_service.model.threshold == 0.05


def test_same_class_duplicates_suppressed_but_smoke_kept():
    service = build_service(sv.Detections(
        xyxy=np.array([[1, 1, 100, 100], [2, 2, 100, 100], [1, 1, 100, 100], [120, 120, 140, 140]]),
        class_id=np.array([0, 0, 1, 0]),
        confidence=np.array([0.7, 0.9, 0.6, 0.5]),
    ))
    result = service.detect(IMAGE_BYTES)
    assert sorted((d.class_name, d.confidence) for d in result.detections) == [
        ("fire", 0.5), ("fire", 0.9), ("smoke", 0.6)
    ]


def test_image_preview_does_not_create_event(client):
    response = post_image(client, IMAGE_BYTES, source="image_test", record=False)
    assert response.json()["detections"]
    assert client.get("/api/v1/events").json()["events"] == []
    assert post_image(client, b"").status_code == 400


def test_high_threshold_removes_all():
    service = build_service()
    response = service.detect(IMAGE_BYTES, confidence_threshold=0.95)

    assert response.detections == []


def test_blank_frame_returns_empty_list():
    service = build_service(sv.Detections.empty())
    response = service.detect(IMAGE_BYTES)

    assert response.detections == []


def test_invalid_image_rejected(client):
    response = post_image(client, b"not-an-image")

    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "INVALID_IMAGE"


def test_invalid_content_type_rejected(client):
    response = post_image(client, IMAGE_BYTES, content_type="text/plain")

    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "INVALID_FILE_TYPE"


def test_oversize_rejected():
    service = build_service(settings=make_settings(max_upload_size_mb=1))
    app.dependency_overrides[ms.get_model_service] = lambda: service._model_service
    app.dependency_overrides[inf.get_inference_service] = lambda: service
    try:
        response = post_image(TestClient(app), b"x" * (1024 * 1024 + 10))
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 413
    assert response.json()["detail"]["code"] == "FILE_TOO_LARGE"


def test_model_not_ready_returns_503():
    service = build_service()
    service._model_service._model = None
    app.dependency_overrides[ms.get_model_service] = lambda: service._model_service
    app.dependency_overrides[inf.get_inference_service] = lambda: service
    try:
        response = post_image(TestClient(app), IMAGE_BYTES)
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "MODEL_NOT_READY"


def test_model_runs_once_per_frame():
    service = build_service()
    service.detect(IMAGE_BYTES)
    service.detect(IMAGE_BYTES)

    assert service._model_service.model.calls == 2


def test_png_encoded_frame_accepted(client):
    image = cv2.imdecode(
        np.frombuffer(IMAGE_BYTES, np.uint8), cv2.IMREAD_COLOR
    )
    ok, buffer = cv2.imencode(".png", image)
    assert ok

    response = post_image(client, buffer.tobytes(), content_type="image/png")

    assert response.status_code == 200


def test_frame_creates_detection_event(client):
    post_image(client, IMAGE_BYTES)

    events = client.get("/api/v1/events").json()["events"]
    assert len(events) == 1
    assert events[0]["class_name"] == "fire"
    assert events[0]["source"] == "webcam"


def test_metrics_unavailable_without_file():
    response = TestClient(app).get("/api/v1/metrics")

    assert response.status_code == 200
    body = response.json()
    if not (ROOT / "evaluation" / "model_metrics.json").exists():
        assert body == {
            "available": False,
            "message": "Belum ada file evaluation/model_metrics.json.",
        }
