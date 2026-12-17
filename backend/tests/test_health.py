import logging
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.core.logging_config import RedactSecretsFilter
from backend.app.main import app
from backend.app.services import model_service as ms

SECRET = "test-secret-key"


def make_settings(**overrides) -> Settings:
    values = dict(
        api_key=SECRET,
        model_id="project-slug/1",
        host="127.0.0.1",
        port=8000,
        confidence=0.25,
        frame_interval_ms=500,
        max_frame_width=640,
        max_upload_size_mb=5,
        database_path=Path("storage/forest_fire.db"),
        cors_origins=["http://localhost:5173"],
    )
    values.update(overrides)
    return Settings(**values)


class FakeModel:
    class_names = ["fire", "smoke"]


class FakeAutoModel:
    calls = 0
    last_kwargs: dict = {}

    @classmethod
    def from_pretrained(cls, *args, **kwargs):
        cls.calls += 1
        cls.last_kwargs = kwargs
        return FakeModel()


class WrongClassModel:
    class_names = ["smoke", "fire"]


class WrongClassAutoModel:
    @classmethod
    def from_pretrained(cls, *args, **kwargs):
        return WrongClassModel()


class BrokenAutoModel:
    @classmethod
    def from_pretrained(cls, *args, **kwargs):
        raise RuntimeError(f"auth failed for {SECRET}")


@pytest.fixture
def fake_inference(monkeypatch):
    FakeAutoModel.calls = 0
    monkeypatch.setitem(
        sys.modules, "inference_models", SimpleNamespace(AutoModel=FakeAutoModel)
    )
    return FakeAutoModel


@pytest.fixture
def loaded_service(fake_inference):
    service = ms.ModelService(make_settings())
    service.load()
    return service


@pytest.fixture
def client(loaded_service):
    app.dependency_overrides[ms.get_model_service] = lambda: loaded_service
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_health_ok(client):
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["model_loaded"] is True
    assert body["runtime"] == "onnx-cpu"
    assert SECRET not in response.text


def test_health_model_not_ready(client, monkeypatch):
    service = ms.ModelService(make_settings(api_key=""))
    service.load()
    app.dependency_overrides[ms.get_model_service] = lambda: service

    response = client.get("/api/v1/health")

    assert response.status_code == 503
    body = response.json()
    assert body["model_loaded"] is False
    assert "ROBOFLOW_API_KEY" in body["error"]


def test_model_info(client, loaded_service):
    response = client.get("/api/v1/model")

    assert response.status_code == 200
    body = response.json()
    assert body["model_id"] == "project-slug/1"
    assert body["device"] == "CPU"
    assert body["loaded"] is True
    assert body["classes"] == [
        {"id": 0, "name": "fire"},
        {"id": 1, "name": "smoke"},
    ]
    assert body["load_time_ms"] == loaded_service.load_time_ms
    assert body["load_time_ms"] is not None
    assert SECRET not in response.text


def test_model_loads_once(fake_inference):
    service = ms.ModelService(make_settings())

    service.load()
    service.load()

    assert fake_inference.calls == 1
    assert service.loaded is True


def test_load_uses_onnx_cpu(fake_inference):
    ms.ModelService(make_settings()).load()

    assert fake_inference.last_kwargs["backend"] == "onnx"
    assert fake_inference.last_kwargs["onnx_execution_providers"] == [
        "CPUExecutionProvider"
    ]


def test_class_mismatch_is_not_loaded(monkeypatch):
    monkeypatch.setitem(
        sys.modules, "inference_models", SimpleNamespace(AutoModel=WrongClassAutoModel)
    )
    service = ms.ModelService(make_settings())

    service.load()

    assert service.loaded is False
    assert "Class model tidak sesuai" in service.error


def test_missing_key_does_not_load(monkeypatch):
    service = ms.ModelService(make_settings(api_key=""))

    service.load()

    assert service.loaded is False
    assert "ROBOFLOW_API_KEY" in service.error


def test_load_error_redacts_secret(monkeypatch):
    monkeypatch.setitem(
        sys.modules, "inference_models", SimpleNamespace(AutoModel=BrokenAutoModel)
    )
    service = ms.ModelService(make_settings())

    service.load()

    assert service.loaded is False
    assert SECRET not in service.error
    assert "***" in service.error


def test_log_filter_redacts_secret():
    log_filter = RedactSecretsFilter([SECRET])
    record = logging.LogRecord(
        "test", logging.INFO, __file__, 1, "key=%s", (SECRET,), None
    )

    log_filter.filter(record)

    assert SECRET not in record.getMessage()
    assert "***" in record.getMessage()
