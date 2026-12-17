from pydantic import BaseModel


class BBox(BaseModel):
    x_min: float
    y_min: float
    x_max: float
    y_max: float


class Detection(BaseModel):
    class_id: int
    class_name: str
    confidence: float
    bbox: BBox


class ImageSize(BaseModel):
    width: int
    height: int


class DetectionResponse(BaseModel):
    request_id: str
    captured_at: str
    inference_ms: float
    image: ImageSize
    detections: list[Detection]
