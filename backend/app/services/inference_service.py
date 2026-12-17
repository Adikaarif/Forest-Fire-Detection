import logging
import threading
import time
import uuid
from datetime import datetime, timezone

import cv2
import numpy as np

from backend.app.core.config import Settings
from backend.app.schemas.detection import BBox, Detection, DetectionResponse, ImageSize
from backend.app.services.model_service import ModelService

logger = logging.getLogger(__name__)
NMS_IOU = 0.5


class InvalidImageError(ValueError):
    pass


class InferenceService:
    """Decode frame, jalankan model singleton, filter confidence, normalisasi bbox."""

    def __init__(self, model_service: ModelService, settings: Settings) -> None:
        self._model_service = model_service
        self._settings = settings
        # ponytail: satu lock global; CPU 8GB laptop tidak kuat inference paralel.
        self._lock = threading.Lock()

    @property
    def settings(self) -> Settings:
        return self._settings

    def detect(
        self, image_bytes: bytes, confidence_threshold: float | None = None
    ) -> DetectionResponse:
        model = self._model_service.model
        if model is None:
            raise RuntimeError("Model belum siap.")

        if not image_bytes:
            raise InvalidImageError("Berkas gambar kosong.")
        image = cv2.imdecode(np.frombuffer(image_bytes, np.uint8), cv2.IMREAD_COLOR)
        if image is None:
            raise InvalidImageError("Gambar tidak dapat dibaca.")

        threshold = (
            self._settings.confidence
            if confidence_threshold is None
            else confidence_threshold
        )
        class_names = self._model_service.class_names

        with self._lock:
            start = time.perf_counter()
            predictions = model(image, confidence=threshold)
            detections = predictions[0].to_supervision()
            if detections is not None and len(detections) > 1:
                detections = detections.with_nms(threshold=NMS_IOU, class_agnostic=False)
            inference_ms = (time.perf_counter() - start) * 1000

        height, width = image.shape[:2]
        results: list[Detection] = []

        if detections is not None and len(detections) > 0:
            for class_id, confidence, (x1, y1, x2, y2) in zip(
                detections.class_id, detections.confidence, detections.xyxy
            ):
                if confidence < threshold:
                    continue
                class_id = int(class_id)
                if not 0 <= class_id < len(class_names):
                    logger.warning("Kelas tidak dikenal: %s", class_id)
                    continue
                x1, y1 = max(0, x1), max(0, y1)
                x2, y2 = min(width, x2), min(height, y2)
                if x2 <= x1 or y2 <= y1:
                    continue
                results.append(
                    Detection(
                        class_id=class_id,
                        class_name=class_names[class_id],
                        confidence=round(float(confidence), 4),
                        bbox=BBox(
                            x_min=float(x1) / width,
                            y_min=float(y1) / height,
                            x_max=float(x2) / width,
                            y_max=float(y2) / height,
                        ),
                    )
                )

        return DetectionResponse(
            request_id=str(uuid.uuid4()),
            captured_at=datetime.now(timezone.utc).isoformat(),
            inference_ms=round(inference_ms, 2),
            image=ImageSize(width=width, height=height),
            detections=results,
        )


_service: InferenceService | None = None


def get_inference_service() -> InferenceService:
    global _service
    if _service is None:
        from backend.app.core.config import get_settings
        from backend.app.services.model_service import get_model_service

        _service = InferenceService(get_model_service(), get_settings())
    return _service
