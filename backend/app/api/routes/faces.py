from __future__ import annotations
import logging, uuid
from pathlib import Path
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from app.core.config import settings
from app.core import db_service as db
from app.models.face import EnrolledPerson, FrameFaceResult, VideoFaceSummary
from app.services import face_service
from app.api.routes.videos import _video_store, _frame_store, _load as _vload

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/faces", tags=["Face Recognition"])

_face_store: dict[str, VideoFaceSummary] = {}
_loaded = False

def _load():
    global _loaded
    if _loaded: return
    _loaded = True; _vload()
    _face_store.update(db.load_all("faces", "video_id", VideoFaceSummary))


# ── Static routes FIRST (before /{video_id} wildcard) ────────────────────────

@router.get("/enrolled", response_model=list[EnrolledPerson])
def list_enrolled():
    return face_service.list_enrolled()


@router.post("/enroll", response_model=EnrolledPerson, status_code=201)
async def enroll_person(name: str = Form(...), photo: UploadFile = File(...)):
    ext = Path(photo.filename).suffix or ".jpg"
    tmp = settings.storage_root / "enrolled_faces" / f"tmp_{uuid.uuid4().hex[:8]}{ext}"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    with open(tmp, "wb") as f:
        f.write(await photo.read())
    try:
        result = face_service.enroll_person(name, str(tmp))
    finally:
        tmp.unlink(missing_ok=True)
    return result


# ── Video-scoped routes ───────────────────────────────────────────────────────

@router.post("/{video_id}/run", response_model=VideoFaceSummary)
def run_face_processing(video_id: str):
    _load()
    video = _video_store.get(video_id)
    if not video: raise HTTPException(404, f"Video '{video_id}' not found.")
    extraction = _frame_store.get(video_id)
    if not extraction: raise HTTPException(400, "Extract frames first.")
    result = face_service.run_face_processing(video, extraction)
    _face_store[video_id] = result
    db.save("faces", "video_id", video_id, result)
    return result


@router.get("/{video_id}", response_model=VideoFaceSummary)
def get_face_summary(video_id: str):
    _load()
    s = _face_store.get(video_id)
    if not s: raise HTTPException(404, "No face results. Run POST /{video_id}/run first.")
    return s


@router.get("/{video_id}/frames/{frame_index}", response_model=FrameFaceResult)
def get_frame_faces(video_id: str, frame_index: int):
    _load()
    s = _face_store.get(video_id)
    if not s: raise HTTPException(404, "No face results.")
    if frame_index < 0 or frame_index >= len(s.frame_results):
        raise HTTPException(404, "Out of range.")
    return s.frame_results[frame_index]


@router.get("/{video_id}/frames/{frame_index}/annotated")
def serve_annotated_face_frame(video_id: str, frame_index: int):
    _load()
    s = _face_store.get(video_id)
    if not s: raise HTTPException(404, "No face results.")
    if frame_index < 0 or frame_index >= len(s.frame_results):
        raise HTTPException(404, "Out of range.")
    p = Path(s.frame_results[frame_index].annotated_file or "")
    if not p.exists(): raise HTTPException(404, f"File missing: {p}")
    return FileResponse(str(p), media_type="image/jpeg")
