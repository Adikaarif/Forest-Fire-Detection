from backend.app.core.config import get_settings
from backend.app.database import repository

# ponytail: setting runtime yang dipakai UI. Retention tidak otomatis; bukti dihapus manual.
LIMITS = {
    "confidence_threshold": (0.05, 0.95),
    "frame_interval_ms": (200, 5000),
    "max_frame_width": (320, 1280),
    "snapshot_jpeg_quality": (50, 100),
    "snapshot_max_storage_mb": (50, 10240),
}
BOOL_KEYS = {"snapshot_storage_enabled"}


def defaults() -> dict:
    settings = get_settings()
    return {
        "confidence_threshold": settings.confidence,
        "frame_interval_ms": settings.frame_interval_ms,
        "max_frame_width": settings.max_frame_width,
        "snapshot_storage_enabled": settings.snapshot_storage_enabled,
        "snapshot_jpeg_quality": settings.snapshot_jpeg_quality,
        "snapshot_max_storage_mb": settings.snapshot_max_storage_mb,
    }


def get_effective() -> dict:
    values = defaults()
    saved = repository.get_settings_values()
    for key in (*LIMITS, *BOOL_KEYS):
        stored = saved.get(key)
        if stored is None:
            continue
        if key in BOOL_KEYS:
            values[key] = stored == "true"
        elif key == "confidence_threshold":
            values[key] = float(stored)
        else:
            values[key] = int(stored)
    return values


def validate(payload: dict) -> dict:
    cleaned: dict = {}
    for key, (low, high) in LIMITS.items():
        if key not in payload or payload[key] is None:
            continue
        raw = payload[key]
        try:
            value = float(raw) if key == "confidence_threshold" else int(raw)
        except (TypeError, ValueError):
            raise ValueError(f"{key} harus berupa angka.") from None
        if not low <= value <= high:
            raise ValueError(f"{key} harus di antara {low} dan {high}.")
        cleaned[key] = value
    for key in BOOL_KEYS:
        if key in payload and payload[key] is not None:
            if not isinstance(payload[key], bool):
                raise ValueError(f"{key} harus true atau false.")
            cleaned[key] = payload[key]
    return cleaned


def update(payload: dict) -> None:
    repository.set_settings_values(validate(payload))
