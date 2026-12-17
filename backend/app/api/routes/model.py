from fastapi import APIRouter, Depends

from backend.app.schemas.model import ModelClass, ModelInfoResponse
from backend.app.services.model_service import ModelService, get_model_service

router = APIRouter(tags=["model"])


@router.get("/model", response_model=ModelInfoResponse)
def model_info(service: ModelService = Depends(get_model_service)) -> ModelInfoResponse:
    settings = service.settings
    return ModelInfoResponse(
        name=settings.model_name,
        model_id=settings.model_id,
        runtime="Roboflow Inference Models / ONNX CPU",
        device="CPU",
        loaded=service.loaded,
        classes=[
            ModelClass(id=index, name=name)
            for index, name in enumerate(service.class_names)
        ],
        load_time_ms=service.load_time_ms,
        error=service.error,
    )
