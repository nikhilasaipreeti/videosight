from __future__ import annotations
import logging
from typing import Optional
from fastapi import APIRouter, HTTPException, Query

from app.core import db_service as db
from app.models.event import Event, EventType, VideoEventSummary
from app.services import event_service
from app.api.routes.videos import _video_store, _load as _vload
from app.api.routes.tracking import _tracking_store, _load as _tload

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Events"])

_event_store: dict[str, VideoEventSummary] = {}
_loaded = False

def _load():
    global _loaded
    if _loaded: return
    _loaded = True; _tload()
    _event_store.update(db.load_all("events", "video_id", VideoEventSummary))


@router.post("/api/events/{video_id}/extract", response_model=VideoEventSummary)
def extract_events(video_id: str):
    _load()
    video = _video_store.get(video_id)
    if not video: raise HTTPException(404, f"Video '{video_id}' not found.")
    tracking = _tracking_store.get(video_id)
    if not tracking: raise HTTPException(400, "Run tracking first.")
    summary = event_service.extract_events(video, tracking)
    _event_store[video_id] = summary
    db.save("events", "video_id", video_id, summary)
    return summary


@router.get("/api/events/{video_id}", response_model=VideoEventSummary)
def get_events(video_id: str):
    _load()
    s = _event_store.get(video_id)
    if not s: raise HTTPException(404, "No events. Run POST /extract first.")
    return s


@router.get("/api/events/{video_id}/list", response_model=list[Event])
def list_events(video_id: str, event_type: Optional[EventType] = Query(None)):
    _load()
    s = _event_store.get(video_id)
    if not s: raise HTTPException(404, "No events.")
    if event_type is None: return s.events
    return [e for e in s.events if e.event_type == event_type]
