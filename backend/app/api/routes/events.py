import csv
import io
import json
import zipfile

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse, StreamingResponse

from backend.app.database import repository
from backend.app.schemas.events import EventListResponse, EventResponse, ReviewUpdate
from backend.app.services import evidence_service

router = APIRouter(tags=["events"])


def _event(event_id: int) -> dict:
    row = repository.event_by_id(event_id)
    if row is None:
        raise HTTPException(404, detail={"code": "EVENT_NOT_FOUND", "message": "Event tidak ditemukan."})
    return row


@router.get("/events", response_model=EventListResponse)
def list_events(
    limit: int = Query(50, ge=1, le=200),
    class_name: str | None = None,
    review_status: str | None = None,
    from_date: str | None = Query(None, alias="from"),
    to_date: str | None = Query(None, alias="to"),
    offset: int = Query(0, ge=0),
) -> EventListResponse:
    rows = repository.list_events(limit, class_name, review_status, from_date, to_date, offset)
    return EventListResponse(events=[EventResponse(**row) for row in rows])


@router.get("/events/summary")
def event_summary() -> dict:
    return {**repository.event_summary(), "events": repository.list_events(limit=5)}


@router.get("/events/export")
def export_events(ids: str = Query(..., description="Comma-separated event IDs")) -> StreamingResponse:
    try:
        event_ids = sorted({int(value) for value in ids.split(",") if value.strip()})
    except ValueError as exc:
        raise HTTPException(422, detail={"code": "INVALID_EVENT_IDS", "message": "ids harus berupa angka."}) from exc
    if not event_ids:
        raise HTTPException(422, detail={"code": "INVALID_EVENT_IDS", "message": "Pilih minimal satu event."})

    rows = [_event(event_id) for event_id in event_ids]
    if any(row["review_status"] == "unreviewed" for row in rows):
        raise HTTPException(
            422,
            detail={
                "code": "EVENT_NOT_REVIEWED",
                "message": "Hanya evidence yang sudah ditinjau dapat diekspor.",
            },
        )
    if any(row["snapshot_status"] != "available" for row in rows):
        raise HTTPException(
            422,
            detail={
                "code": "SNAPSHOT_NOT_AVAILABLE",
                "message": "Setiap event yang diekspor harus memiliki evidence.",
            },
        )
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        csv_buffer = io.StringIO()
        fields = [key for key in rows[0] if key != "snapshot_detections"]
        writer = csv.DictWriter(csv_buffer, fieldnames=fields)
        writer.writeheader()
        writer.writerows([{key: row[key] for key in fields} for row in rows])
        bundle.writestr("metadata.csv", csv_buffer.getvalue())
        bundle.writestr("metadata.json", json.dumps(rows, indent=2))
        for row in rows:
            for kind in ("original", "annotated"):
                path = evidence_service.resolve_snapshot(row[f"{kind}_snapshot_path"])
                if path:
                    bundle.write(path, f"event-{row['id']}/{kind}.jpg")
    archive.seek(0)
    return StreamingResponse(
        archive,
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=detection-evidence.zip"},
    )


@router.patch("/events/{event_id}", response_model=EventResponse)
def update_review(event_id: int, payload: ReviewUpdate) -> EventResponse:
    if payload.review_status not in repository.REVIEW_STATUSES:
        raise HTTPException(
            422,
            detail={"code": "INVALID_REVIEW_STATUS", "message": "review_status harus unreviewed, confirmed, atau false_positive."},
        )
    row = repository.set_review_status(event_id, payload.review_status, payload.review_note)
    if row is None:
        raise HTTPException(404, detail={"code": "EVENT_NOT_FOUND", "message": "Event tidak ditemukan."})
    return EventResponse(**row)


@router.get("/events/{event_id}/snapshot/{kind}")
def event_snapshot(event_id: int, kind: str, download: bool = False) -> FileResponse:
    if kind not in {"original", "annotated"}:
        raise HTTPException(404, detail={"code": "SNAPSHOT_NOT_FOUND", "message": "Jenis snapshot tidak ditemukan."})
    row = _event(event_id)
    path = evidence_service.resolve_snapshot(row[f"{kind}_snapshot_path"])
    if path is None:
        raise HTTPException(404, detail={"code": "SNAPSHOT_NOT_FOUND", "message": "Evidence unavailable."})
    # Inline untuk perbesar; attachment hanya saat pengguna memilih Unduh.
    return FileResponse(
        path,
        media_type="image/jpeg",
        filename=f"event-{event_id}-{kind}.jpg" if download else None,
    )


@router.delete("/events/{event_id}/snapshot", response_model=EventResponse)
def delete_snapshot(event_id: int) -> EventResponse:
    row = _event(event_id)
    evidence_service.delete_snapshot(row["original_snapshot_path"])
    evidence_service.delete_snapshot(row["annotated_snapshot_path"])
    return EventResponse(**repository.clear_snapshot(event_id))
