import logging
import threading
import time
from datetime import datetime, timedelta, timezone

from backend.app.core.config import get_settings
from backend.app.database import repository
from backend.app.schemas.detection import Detection
from backend.app.services import evidence_service, settings_service

logger = logging.getLogger(__name__)


class EventService:
    """Merge repeat detections and retain only best processed frame per active event."""

    _lock = threading.RLock()
    _candidates: dict[int, dict] = {}
    _timers: dict[int, threading.Timer] = {}

    def __init__(self, window_seconds: int | None = None) -> None:
        self._window = get_settings().event_window_seconds if window_seconds is None else window_seconds

    def _finish(self, event_id: int, timed: bool = False) -> None:
        with self._lock:
            candidate = self._candidates.get(event_id)
            if candidate is None:
                return
            timer = self._timers.pop(event_id, None)
            if timer:
                timer.cancel()
            if timed and candidate["deadline"] > time.monotonic():
                self._schedule_finish(event_id)
                return
            candidate = self._candidates.pop(event_id)

        settings = settings_service.get_effective()
        if not settings["snapshot_storage_enabled"]:
            return
        snapshot = evidence_service.save_snapshot(
            event_id,
            candidate["timestamp"],
            candidate["image_bytes"],
            candidate["detections"],
            settings["snapshot_jpeg_quality"],
            settings["snapshot_max_storage_mb"],
        )
        if snapshot:
            repository.set_snapshot(event_id, snapshot)
        else:
            # Evidence tetap tercatat gagal, bukan disamarkan sebagai event historis.
            repository.set_snapshot(event_id, {"snapshot_status": "failed"})

    def _schedule_finish(self, event_id: int) -> None:
        candidate = self._candidates.get(event_id)
        if candidate is None or event_id in self._timers:
            return
        delay = max(0, candidate["deadline"] - time.monotonic())
        timer = threading.Timer(delay, self._finish, args=(event_id, True))
        timer.daemon = True
        self._timers[event_id] = timer
        timer.start()

    @classmethod
    def flush_pending(cls) -> None:
        """Persist best candidates during a clean backend shutdown."""
        service = cls()
        with cls._lock:
            event_ids = list(cls._candidates)
        for event_id in event_ids:
            service._finish(event_id)

    def record(
        self,
        detections: list[Detection],
        source: str = "webcam",
        image_bytes: bytes | None = None,
    ) -> list[int]:
        if not detections:
            return []

        # Satu observasi per kelas per frame, meski ada beberapa objek.
        best: dict[str, Detection] = {}
        for detection in detections:
            previous = best.get(detection.class_name)
            if previous is None or detection.confidence > previous.confidence:
                best[detection.class_name] = detection
        touched: list[int] = []

        with self._lock:
            now = datetime.now(timezone.utc)
            seen_at = now.isoformat()
            cutoff = now - timedelta(seconds=self._window)
            for detection in best.values():
                latest = repository.latest_event(detection.class_name, source)
                # Snapshot tersedia berarti event sudah ditutup; jangan ubah bukti immutable.
                if (
                    latest
                    and latest["snapshot_status"] == "unavailable"
                    and datetime.fromisoformat(latest["last_seen_at"]) >= cutoff
                ):
                    event_id = latest["id"]
                    repository.update_event(event_id, seen_at, detection.confidence, source)
                else:
                    # Event lama sudah berakhir; bukti kandidatnya dibuat immutable.
                    if latest:
                        self._finish(latest["id"])
                    event_id = repository.insert_event(detection.class_name, detection.confidence, source, seen_at)
                touched.append(event_id)

                candidate = self._candidates.get(event_id)
                if image_bytes and (candidate is None or detection.confidence > candidate["confidence"]):
                    # Original dan anotasi berasal dari frame yang sama dengan inferensi YOLO.
                    self._candidates[event_id] = {
                        "confidence": detection.confidence,
                        "timestamp": seen_at,
                        "image_bytes": image_bytes,
                        "detections": detections,
                    }
                # Perpanjang tenggat tanpa membuat thread baru pada setiap frame.
                if event_id in self._candidates:
                    self._candidates[event_id]["deadline"] = time.monotonic() + self._window
                    self._schedule_finish(event_id)

        return touched
