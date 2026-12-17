from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile

from backend.app.schemas.detection import DetectionResponse
from backend.app.services import settings_service
from backend.app.services.event_service import EventService
from backend.app.services.inference_service import (
    InferenceService,
    InvalidImageError,
    get_inference_service,
)
from backend.app.services.model_service import ModelService, get_model_service

router = APIRouter(tags=["detections"])

ALLOWED_TYPES = {"image/jpeg", "image/png"}
ALLOWED_SOURCES = {"webcam", "image_test"}


@router.post(
    "/detections/frame",
    response_model=DetectionResponse,
    responses={400: {}, 413: {}, 503: {}},
)
def detect_frame(
    file: UploadFile = File(...),
    confidence_threshold: float | None = Query(None, ge=0.0, le=1.0),
    source: str = Query("webcam"),
    record: bool = Query(True),
    model_service: ModelService = Depends(get_model_service),
    service: InferenceService = Depends(get_inference_service),
) -> DetectionResponse:
    if source not in ALLOWED_SOURCES:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "INVALID_SOURCE",
                "message": "source harus webcam atau image_test.",
            },
        )

    if not model_service.loaded:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "MODEL_NOT_READY",
                "message": "Model belum berhasil dimuat. Periksa status backend.",
            },
        )

    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "INVALID_FILE_TYPE",
                "message": "File harus JPEG atau PNG.",
            },
        )

    limit = service.settings.max_upload_size_mb * 1024 * 1024
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(
            status_code=413,
            detail={
                "code": "FILE_TOO_LARGE",
                "message": f"Ukuran file melebihi {service.settings.max_upload_size_mb} MB.",
            },
        )

    threshold = (
        confidence_threshold
        if confidence_threshold is not None
        else settings_service.get_effective()["confidence_threshold"]
    )

    try:
        result = service.detect(data, threshold)
    except InvalidImageError as exc:
        raise HTTPException(
            status_code=400,
            detail={"code": "INVALID_IMAGE", "message": str(exc)},
        ) from exc

    # Frame ini benar-benar sudah diproses YOLO; hanya kandidat terbaik event yang disimpan.
    if record:
        EventService().record(result.detections, source, data)
    return result
