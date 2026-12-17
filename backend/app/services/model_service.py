import logging
import time
from typing import Any

from backend.app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

EXPECTED_CLASSES = ["fire", "smoke"]


class ModelService:
    """Menyimpan satu object model selama proses backend hidup."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._model: Any | None = None
        self._error: str | None = None
        self._load_time_ms: float | None = None

    @property
    def settings(self) -> Settings:
        return self._settings

    @property
    def loaded(self) -> bool:
        return self._model is not None

    @property
    def error(self) -> str | None:
        return self._error

    @property
    def load_time_ms(self) -> float | None:
        return self._load_time_ms

    @property
    def model(self) -> Any:
        return self._model

    @property
    def class_names(self) -> list[str]:
        if self._model is None:
            return []
        return list(getattr(self._model, "class_names", EXPECTED_CLASSES))

    def _safe(self, message: str) -> str:
        if self._settings.api_key:
            return message.replace(self._settings.api_key, "***")
        return message

    def load(self) -> None:
        if self._model is not None:
            return

        if self._settings.config_error:
            self._error = self._settings.config_error
            logger.error("Model tidak dimuat: %s", self._error)
            return

        logger.info("Memuat model %s (ONNX CPU)...", self._settings.model_id)
        start = time.perf_counter()

        try:
            from inference_models import AutoModel

            model = AutoModel.from_pretrained(
                self._settings.model_id,
                api_key=self._settings.api_key,
                backend="onnx",
                onnx_execution_providers=["CPUExecutionProvider"],
            )
        except Exception as exc:  # noqa: BLE001 - error harus dilaporkan ke health
            self._error = self._safe(f"Gagal memuat model: {type(exc).__name__}: {exc}")
            logger.error("Model gagal dimuat: %s", self._error)
            return

        class_names = list(getattr(model, "class_names", EXPECTED_CLASSES))
        if class_names != EXPECTED_CLASSES:
            self._error = (
                "Class model tidak sesuai: "
                f"ditemukan {class_names}, diharapkan {EXPECTED_CLASSES}."
            )
            logger.error(self._error)
            return

        self._load_time_ms = (time.perf_counter() - start) * 1000
        self._model = model
        self._error = None
        logger.info(
            "Model loaded in %.2f ms (classes: %s)",
            self._load_time_ms,
            ", ".join(class_names),
        )


_service: ModelService | None = None


def get_model_service() -> ModelService:
    global _service
    if _service is None:
        _service = ModelService(get_settings())
    return _service
