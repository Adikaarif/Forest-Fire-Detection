import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.api.routes import metrics as metrics_route
from backend.app.main import app

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def client():
    return TestClient(app)


def test_metrics_exposes_two_separate_sources(client):
    body = client.get("/api/v1/metrics").json()

    assert body["available"] is True
    assert body["official"]["source"].startswith("Roboflow")
    assert body["independent"]["available"] is True
    # Sumber tidak boleh tercampur.
    assert "metrics" in body["official"]
    assert "per_class" in body["independent"]


def test_official_metrics_are_untouched(client):
    official = client.get("/api/v1/metrics").json()["official"]["metrics"]

    assert official["precision"] == 0.826
    assert official["recall"] == 0.749
    assert official["f1_score"] == 0.785
    assert official["map50"] == 0.788
    assert official["map50_95"] == 0.515


def test_independent_metrics_are_internally_consistent(client):
    independent = client.get("/api/v1/metrics").json()["independent"]

    for name, values in independent["per_class"].items():
        tp, fp, fn = values["tp"], values["fp"], values["fn"]
        assert values["precision"] == pytest.approx(tp / (tp + fp), abs=1e-4), name
        assert values["recall"] == pytest.approx(tp / (tp + fn), abs=1e-4), name
        expected_f1 = 2 * values["precision"] * values["recall"] / (
            values["precision"] + values["recall"]
        )
        assert values["f1"] == pytest.approx(expected_f1, abs=1e-3), name

    macro = independent["macro"]
    for key in ("precision", "recall", "f1"):
        mean = sum(values[key] for values in independent["per_class"].values()) / 2
        assert macro[key] == pytest.approx(mean, abs=1e-4), key


def test_independent_confusion_matrix_matches_counts(client):
    independent = client.get("/api/v1/metrics").json()["independent"]
    matrix = independent["confusion_matrix"]["matrix"]

    assert matrix[0][0] == independent["per_class"]["fire"]["tp"]
    assert matrix[1][1] == independent["per_class"]["smoke"]["tp"]
    assert matrix[2][0] == independent["per_class"]["fire"]["fp"]
    assert matrix[2][1] == independent["per_class"]["smoke"]["fp"]
    assert independent["confusion_matrix"]["false_negative"] == {
        "fire": independent["per_class"]["fire"]["fn"],
        "smoke": independent["per_class"]["smoke"]["fn"],
    }


def test_independent_thresholds_are_recorded(client):
    method = client.get("/api/v1/metrics").json()["independent"]["method"]

    assert method["iou_threshold"] == 0.5
    assert 0.05 <= method["confidence_threshold"] <= 0.95
    assert "validation" in method["confidence_source"].lower()


def test_independent_uses_held_out_test_split(client):
    dataset = client.get("/api/v1/metrics").json()["independent"]["dataset"]

    assert dataset["split"] == "test"
    assert dataset["images"] == 157


def test_current_metrics_require_matching_model(client, monkeypatch, tmp_path):
    path = tmp_path / "current.json"
    monkeypatch.setattr(metrics_route, "CURRENT_PATH", path)
    path.write_text('{"model":{"model_id":"other-model"}}')
    assert client.get("/api/v1/metrics").json()["current"] is None


def test_current_scores_match_real_cached_predictions():
    from evaluation.run_evaluation import OUTPUT, RAW_DIR, evaluate, load_records, suppress_duplicates

    report = json.loads(OUTPUT.read_text(encoding="utf-8"))
    raw_path = RAW_DIR / "current_test.json"
    if not raw_path.exists():
        pytest.skip("Cache prediksi berasal dari dataset lokal.")
    raw = load_records(raw_path, "test", report["model"]["model_id"])
    threshold = report["method"]["confidence_threshold"]
    assert len(raw) == report["dataset"]["images"]
    assert evaluate(raw, threshold)["macro"] == report["before_nms"]["macro"]
    assert evaluate(suppress_duplicates(raw), threshold)["per_class"] == report["per_class"]
    with pytest.raises(SystemExit):
        load_records(RAW_DIR / "current_test.json", "test", "other-model")


def test_missing_files_report_not_available(client, monkeypatch, tmp_path):
    monkeypatch.setattr(metrics_route, "CURRENT_PATH", tmp_path / "missing3.json")
    monkeypatch.setattr(metrics_route, "OFFICIAL_PATH", tmp_path / "missing.json")
    monkeypatch.setattr(metrics_route, "INDEPENDENT_PATH", tmp_path / "missing2.json")

    body = client.get("/api/v1/metrics").json()

    assert body["available"] is False
    assert body["official"] is None
    assert body["independent"] == {"available": False}
