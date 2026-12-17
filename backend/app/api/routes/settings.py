from fastapi import APIRouter, HTTPException

from backend.app.schemas.events import SettingsResponse, SettingsUpdate
from backend.app.services import evidence_service, settings_service

router = APIRouter(tags=["settings"])


@router.get("/settings", response_model=SettingsResponse)
def get_settings_endpoint() -> SettingsResponse:
    return SettingsResponse(
        **settings_service.get_effective(), snapshot_storage_bytes=evidence_service.storage_usage_bytes()
    )


@router.put("/settings", response_model=SettingsResponse)
def update_settings_endpoint(payload: SettingsUpdate) -> SettingsResponse:
    try:
        settings_service.update(payload.model_dump(exclude_none=True))
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail={"code": "INVALID_SETTING", "message": str(exc)},
        ) from exc
    return get_settings_endpoint()
