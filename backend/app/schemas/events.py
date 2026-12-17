from pydantic import BaseModel, Field


class EventResponse(BaseModel):
    id: int
    class_name: str
    first_seen_at: str
    last_seen_at: str
    max_confidence: float
    detection_count: int
    source: str
    review_status: str
    original_snapshot_path: str | None = None
    annotated_snapshot_path: str | None = None
    snapshot_timestamp: str | None = None
    snapshot_status: str = "unavailable"
    snapshot_detections: str | None = None
    snapshot_object_count: int | None = None
    reviewed_at: str | None = None
    review_note: str | None = None
    created_at: str
    updated_at: str


class EventListResponse(BaseModel):
    events: list[EventResponse]


class ReviewUpdate(BaseModel):
    review_status: str
    review_note: str | None = Field(None, max_length=1000)


class SettingsResponse(BaseModel):
    confidence_threshold: float
    frame_interval_ms: int
    max_frame_width: int
    snapshot_storage_enabled: bool
    snapshot_jpeg_quality: int
    snapshot_max_storage_mb: int
    snapshot_storage_bytes: int


class SettingsUpdate(BaseModel):
    confidence_threshold: float | None = None
    frame_interval_ms: int | None = None
    max_frame_width: int | None = None
    snapshot_storage_enabled: bool | None = None
    snapshot_jpeg_quality: int | None = None
    snapshot_max_storage_mb: int | None = None
