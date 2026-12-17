import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[3]

# .env dibaca dari root project, bukan dari current working directory.
load_dotenv(ROOT_DIR / ".env")


def _int_env(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


def _float_env(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except ValueError:
        return default


def _bool_env(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    api_key: str
    model_id: str
    host: str
    port: int
    confidence: float
    frame_interval_ms: int
    max_frame_width: int
    max_upload_size_mb: int
    database_path: Path
    cors_origins: list[str]
    event_window_seconds: int = 10
    snapshot_storage_enabled: bool = True
    snapshot_jpeg_quality: int = 85
    snapshot_max_storage_mb: int = 1024
    model_name: str = "YOLO26 Nano"

    @property
    def config_error(self) -> str | None:
        if not self.api_key:
            return "ROBOFLOW_API_KEY belum diatur di .env."
        if not self.model_id:
            return "ROBOFLOW_MODEL_ID belum diatur di .env."
        return None


@lru_cache
def get_settings() -> Settings:
    database_path = Path(os.getenv("DATABASE_PATH", "storage/forest_fire.db"))
    if not database_path.is_absolute():
        database_path = ROOT_DIR / database_path

    return Settings(
        api_key=os.getenv("ROBOFLOW_API_KEY", "").strip(),
        model_id=os.getenv("ROBOFLOW_MODEL_ID", "").strip(),
        host=os.getenv("APP_HOST", "127.0.0.1"),
        port=_int_env("APP_PORT", 8000),
        confidence=_float_env("MODEL_CONFIDENCE", 0.25),
        frame_interval_ms=_int_env("CAMERA_FRAME_INTERVAL_MS", 500),
        max_frame_width=_int_env("MAX_FRAME_WIDTH", 640),
        max_upload_size_mb=_int_env("MAX_UPLOAD_SIZE_MB", 5),
        database_path=database_path,
        cors_origins=[
            origin.strip()
            for origin in os.getenv(
                "CORS_ORIGINS",
                "http://localhost:5173,http://127.0.0.1:5173",
            ).split(",")
            if origin.strip()
        ],
        event_window_seconds=_int_env("EVENT_WINDOW_SECONDS", 10),
        snapshot_storage_enabled=_bool_env("SNAPSHOT_STORAGE_ENABLED", True),
        snapshot_jpeg_quality=_int_env("SNAPSHOT_JPEG_QUALITY", 85),
        snapshot_max_storage_mb=_int_env("SNAPSHOT_MAX_STORAGE_MB", 1024),
    )
