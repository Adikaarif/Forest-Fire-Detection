"""Store one highest-confidence processed frame per event as local evidence."""

import json
import logging
import os
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

from backend.app.core.config import ROOT_DIR
from backend.app.schemas.detection import Detection

logger = logging.getLogger(__name__)
SNAPSHOTS_DIR = ROOT_DIR / "storage" / "detection_snapshots"


def _safe_relative(path: Path) -> str:
    return path.relative_to(SNAPSHOTS_DIR).as_posix()


def _annotate(image: np.ndarray, detections: list[Detection]) -> np.ndarray:
    result = image.copy()
    height, width = result.shape[:2]
    for detection in detections:
        box = detection.bbox
        x1, y1 = round(box.x_min * width), round(box.y_min * height)
        x2, y2 = round(box.x_max * width), round(box.y_max * height)
        color = (12, 89, 232) if detection.class_name == "fire" else (125, 125, 125)
        cv2.rectangle(result, (x1, y1), (x2, y2), color, 2)
        label = f"{detection.class_name} {detection.confidence:.2f}"
        cv2.putText(result, label, (x1, max(18, y1 - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2)
    return result


def detection_metadata(detections: list[Detection]) -> str:
    return json.dumps([d.model_dump() for d in detections], separators=(",", ":"))


def save_snapshot(
    event_id: int,
    timestamp: str,
    image_bytes: bytes,
    detections: list[Detection],
    quality: int,
    max_storage_mb: int,
) -> dict | None:
    """Write immutable evidence once. Return relative paths or None after a safe failure."""
    if storage_usage_bytes() + len(image_bytes) * 2 > max_storage_mb * 1024 * 1024:
        logger.warning("Snapshot event %s dilewati: batas storage evidence tercapai", event_id)
        return None
    image = cv2.imdecode(np.frombuffer(image_bytes, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        logger.warning("Snapshot event %s dilewati: frame tidak dapat dibaca", event_id)
        return None

    try:
        stamp = datetime.fromisoformat(timestamp)
        folder = SNAPSHOTS_DIR / f"{stamp:%Y}" / f"{stamp:%m}" / f"{stamp:%d}" / str(event_id)
        folder.mkdir(parents=True, exist_ok=True)
        original = folder / "original.jpg"
        annotated = folder / "annotated.jpg"
        params = [cv2.IMWRITE_JPEG_QUALITY, quality]
        if not cv2.imwrite(str(original), image, params):
            raise OSError("Gagal menulis original.jpg")
        if not cv2.imwrite(str(annotated), _annotate(image, detections), params):
            original.unlink(missing_ok=True)
            raise OSError("Gagal menulis annotated.jpg")
        return {
            "original_snapshot_path": _safe_relative(original),
            "annotated_snapshot_path": _safe_relative(annotated),
            "snapshot_timestamp": timestamp,
            "snapshot_status": "available",
            "snapshot_detections": detection_metadata(detections),
            "snapshot_object_count": len(detections),
        }
    except (OSError, ValueError, cv2.error) as exc:
        logger.warning("Snapshot event %s gagal disimpan: %s", event_id, exc)
        return None


def resolve_snapshot(relative_path: str | None) -> Path | None:
    if not relative_path:
        return None
    root = SNAPSHOTS_DIR.resolve()
    path = (root / relative_path).resolve()
    if root not in path.parents or not path.is_file():
        return None
    return path


def delete_snapshot(relative_path: str | None) -> None:
    path = resolve_snapshot(relative_path)
    if path:
        path.unlink(missing_ok=True)
        try:
            path.parent.rmdir()
        except OSError:
            pass


def storage_usage_bytes() -> int:
    if not SNAPSHOTS_DIR.exists():
        return 0
    return sum(path.stat().st_size for path in SNAPSHOTS_DIR.rglob("*") if path.is_file())
