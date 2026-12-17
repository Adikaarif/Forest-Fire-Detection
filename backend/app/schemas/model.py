from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    backend: str
    model_loaded: bool
    runtime: str
    error: str | None = None


class ModelClass(BaseModel):
    id: int
    name: str


class ModelInfoResponse(BaseModel):
    name: str
    model_id: str
    runtime: str
    device: str
    loaded: bool
    classes: list[ModelClass]
    load_time_ms: float | None = None
    error: str | None = None
