from __future__ import annotations
import logging
from pathlib import Path
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

from app.core import db_service as db
from app.models.detection import FrameDetectionResult, VideoDetectionSummary
from app.services import detection_service
from app.api.routes.videos import _video_store, _frame_store, _load as _vload

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/detections", tags=["Detections"])

_detection_store: dict[str, VideoDetectionSummary] = {}
_loaded = False

def _load():
    global _loaded
    if _loaded: return
    _loaded = True; _vload()
    _detection_store.update(db.load_all("detections", "video_id", VideoDetectionSummary))


@router.post("/{video_id}/run", response_model=VideoDetectionSummary)
def run_detection(video_id: str,
                  confidence: float = Query(0.25, ge=0.01, le=1.0),
                  model: str = Query("yolov8n.pt")):
    _load()
    video = _video_store.get(video_id)
    if not video: raise HTTPException(404, f"Video '{video_id}' not found.")
    extraction = _frame_store.get(video_id)
    if not extraction: raise HTTPException(400, "Extract frames first.")
    summary = detection_service.run_detection(video, extraction, confidence, model)
    _detection_store[video_id] = summary
    if not db.save("detections", "video_id", video_id, summary):
        _detection_store.pop(video_id, None)
        raise HTTPException(503, "Detection completed, but its results could not be persisted.")
    return summary


@router.get("/{video_id}", response_model=VideoDetectionSummary)
def get_detection_summary(video_id: str):
    _load()
    s = _detection_store.get(video_id)
    if not s: raise HTTPException(404, "No detection results. Run POST /run first.")
    return s


@router.get("/{video_id}/frames/{frame_index}", response_model=FrameDetectionResult)
def get_frame_detection(video_id: str, frame_index: int):
    _load()
    s = _detection_store.get(video_id)
    if not s: raise HTTPException(404, "No detections.")
    if frame_index < 0 or frame_index >= len(s.frame_results):
        raise HTTPException(404, "frame_index out of range.")
    return s.frame_results[frame_index]


@router.get("/{video_id}/frames/{frame_index}/annotated")
def serve_annotated_frame(video_id: str, frame_index: int):
    _load()
    s = _detection_store.get(video_id)
    if not s: raise HTTPException(404, "No detections.")
    if frame_index < 0 or frame_index >= len(s.frame_results):
        raise HTTPException(404, "Out of range.")
    p = Path(s.frame_results[frame_index].annotated_file or "")
    if not p.exists(): raise HTTPException(404, f"File missing: {p}")
    return FileResponse(str(p), media_type="image/jpeg")
