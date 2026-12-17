from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from backend.app.schemas.model import HealthResponse
from backend.app.services.model_service import ModelService, get_model_service

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    responses={503: {"model": HealthResponse}},
)
def health(service: ModelService = Depends(get_model_service)) -> JSONResponse:
    ready = service.loaded
    body = HealthResponse(
        status="ok" if ready else "model_not_ready",
        backend="fastapi",
        model_loaded=ready,
        runtime="onnx-cpu",
        error=None if ready else service.error,
    )
    return JSONResponse(
        status_code=200 if ready else 503,
        content=body.model_dump(),
    )
