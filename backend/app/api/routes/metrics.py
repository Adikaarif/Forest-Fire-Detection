import json

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from backend.app.core.config import ROOT_DIR, get_settings

router = APIRouter(tags=["metrics"])

OFFICIAL_PATH = ROOT_DIR / "evaluation" / "model_metrics.json"
INDEPENDENT_PATH = ROOT_DIR / "evaluation" / "independent_metrics.json"
CURRENT_PATH = ROOT_DIR / "evaluation" / "current_metrics.json"
ARTIFACTS_DIR = ROOT_DIR / "evaluation" / "artifacts"


def _read(path):
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


@router.get("/metrics")
def metrics() -> dict:
    """Jangan tampilkan hasil pengujian model lama sebagai performa model aktif."""
    official = _read(OFFICIAL_PATH)
    independent = _read(INDEPENDENT_PATH)
    current = _read(CURRENT_PATH)
    if current and current["model"]["model_id"] != get_settings().model_id:
        current = None

    if official is None and independent is None and current is None:
        return {
            "available": False,
            "official": None,
            "independent": {"available": False},
            "message": "Belum ada file metrik evaluasi di folder evaluation/.",
        }

    return {
        "available": official is not None,
        "current": current,
        "official": official,
        "independent": (
            {"available": True, **independent}
            if independent
            else {"available": False}
        ),
    }


@router.get("/metrics/artifact/{filename}")
def artifact(filename: str) -> FileResponse:
    path = (ARTIFACTS_DIR / filename).resolve()
    # Cegah path traversal keluar dari folder artifacts.
    if ARTIFACTS_DIR.resolve() not in path.parents or not path.is_file():
        raise HTTPException(
            status_code=404,
            detail={"code": "ARTIFACT_NOT_FOUND", "message": "Gambar tidak ditemukan."},
        )
    return FileResponse(path)
