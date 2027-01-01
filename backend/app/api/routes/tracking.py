from __future__ import annotations
import logging
from pathlib import Path
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

from app.core import db_service as db
from app.models.tracking import FrameTrackingResult, PersonTrack, VideoTrackingSummary
from app.services import tracking_service
from app.api.routes.videos import _video_store, _frame_store, _load as _vload

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/tracking", tags=["Tracking"])

_tracking_store: dict[str, VideoTrackingSummary] = {}
_loaded = False

def _load():
    global _loaded
    if _loaded: return
    _loaded = True; _vload()
    _tracking_store.update(db.load_all("tracking", "video_id", VideoTrackingSummary))


@router.post("/{video_id}/run", response_model=VideoTrackingSummary)
def run_tracking(video_id: str,
                 confidence: float = Query(0.25, ge=0.01, le=1.0),
                 model: str = Query("yolov8n.pt"),
                 tracker: str = Query("bytetrack.yaml")):
    _load()
    video = _video_store.get(video_id)
    if not video: raise HTTPException(404, f"Video '{video_id}' not found.")
    extraction = _frame_store.get(video_id)
    if not extraction: raise HTTPException(400, "Extract frames first.")
    summary = tracking_service.run_tracking(video, extraction, confidence, model, tracker)
    _tracking_store[video_id] = summary
    if not db.save("tracking", "video_id", video_id, summary):
        _tracking_store.pop(video_id, None)
        raise HTTPException(503, "Tracking completed, but its results could not be persisted.")
    return summary


@router.get("/{video_id}", response_model=VideoTrackingSummary)
def get_tracking_summary(video_id: str):
    _load()
    return _t404(video_id)


@router.get("/{video_id}/tracks", response_model=list[PersonTrack])
def list_tracks(video_id: str):
    _load()
    return _t404(video_id).person_tracks


@router.get("/{video_id}/tracks/{track_id}", response_model=PersonTrack)
def get_track(video_id: str, track_id: int):
    _load()
    for t in _t404(video_id).person_tracks:
        if t.track_id == track_id: return t
    raise HTTPException(404, f"Track {track_id} not found.")


@router.get("/{video_id}/frames/{frame_index}", response_model=FrameTrackingResult)
def get_frame_tracking(video_id: str, frame_index: int):
    _load()
    s = _t404(video_id)
    if frame_index < 0 or frame_index >= len(s.frame_results):
        raise HTTPException(404, "Out of range.")
    return s.frame_results[frame_index]


@router.get("/{video_id}/frames/{frame_index}/annotated")
def serve_annotated_tracking_frame(video_id: str, frame_index: int):
    _load()
    s = _t404(video_id)
    if frame_index < 0 or frame_index >= len(s.frame_results):
        raise HTTPException(404, "Out of range.")
    p = Path(s.frame_results[frame_index].annotated_file or "")
    if not p.exists(): raise HTTPException(404, f"File missing: {p}")
    return FileResponse(str(p), media_type="image/jpeg")


def _t404(video_id: str) -> VideoTrackingSummary:
    s = _tracking_store.get(video_id)
    if not s: raise HTTPException(404, "No tracking results. Run POST /run first.")
    return s
