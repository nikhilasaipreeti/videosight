"""
Video endpoints — upload, extract frames, serve images.
All metadata stored in MongoDB via db_service.
"""
from __future__ import annotations
import logging, shutil
from pathlib import Path
from typing import Literal, Optional

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse

from app.core.config import settings
from app.core import db_service as db
from app.models.video import FrameExtractionResult, VideoMetadata, VideoUploadResponse
from app.services import frame_service, video_service
from app.services.youtube_service import download_youtube_video

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/videos", tags=["Videos"])

# ── in-memory cache (loaded from MongoDB on first request) ────────────────────
_video_store: dict[str, VideoMetadata]         = {}
_frame_store: dict[str, FrameExtractionResult] = {}
_loaded = False


def _load():
    global _loaded
    if _loaded: return
    _loaded = True
    _video_store.update(db.load_all("videos", "video_id", VideoMetadata))
    _frame_store.update(db.load_all("frames", "video_id", FrameExtractionResult))
    logger.info("Loaded %d videos, %d frame sets from DB.", len(_video_store), len(_frame_store))


# ── Upload ────────────────────────────────────────────────────────────────────

@router.post("/upload", response_model=VideoUploadResponse, status_code=201)
async def upload_video(file: UploadFile = File(...)):
    _load()
    meta = await video_service.ingest_upload(file)

    existing = db.find_by_field(
        "videos", "file_sha256", meta.file_sha256, VideoMetadata
    ) if meta.file_sha256 else None
    if existing:
        if not Path(existing.file_path).exists():
            existing = None
    if existing:
        Path(meta.file_path).unlink(missing_ok=True)
        _video_store[existing.video_id] = existing
        return VideoUploadResponse(
            video_id=existing.video_id,
            original_filename=existing.original_filename,
            file_size_bytes=existing.file_size_bytes,
            fps=existing.fps,
            width=existing.width,
            height=existing.height,
            total_frames=existing.total_frames,
            duration_seconds=existing.duration_seconds,
            message="This video was already uploaded; existing video ID returned.",
        )

    _video_store[meta.video_id] = meta
    if not db.save("videos", "video_id", meta.video_id, meta):
        _video_store.pop(meta.video_id, None)
        Path(meta.file_path).unlink(missing_ok=True)
        mongo_error = db.last_mongo_error() or "unknown MongoDB error"
        raise HTTPException(
            status_code=503,
            detail=(
                f"MongoDB save failed ({mongo_error}). Upload was not confirmed. "
                "Check the Render MONGODB_URI, Atlas cluster status, and Atlas Network Access "
                "IP allowlist; then retry."
            ),
        )
    return VideoUploadResponse(
        video_id=meta.video_id, original_filename=meta.original_filename,
        file_size_bytes=meta.file_size_bytes, fps=meta.fps,
        width=meta.width, height=meta.height,
        total_frames=meta.total_frames, duration_seconds=meta.duration_seconds,
    )


@router.post("/youtube", response_model=VideoUploadResponse, status_code=201)
async def import_youtube(url: str = Form(...)):
    _load()
    path = await download_youtube_video(url)
    meta = video_service.ingest_local_path(path, source_url=url)
    _video_store[meta.video_id] = meta
    if not db.save("videos", "video_id", meta.video_id, meta):
        _video_store.pop(meta.video_id, None)
        Path(meta.file_path).unlink(missing_ok=True)
        raise HTTPException(
            status_code=503,
            detail="Video metadata could not be saved to MongoDB. The import was not confirmed.",
        )
    return VideoUploadResponse(
        video_id=meta.video_id, original_filename=meta.original_filename,
        file_size_bytes=meta.file_size_bytes, fps=meta.fps,
        width=meta.width, height=meta.height,
        total_frames=meta.total_frames, duration_seconds=meta.duration_seconds,
    )


# ── Listing ───────────────────────────────────────────────────────────────────

@router.get("/", response_model=list[VideoMetadata])
def list_videos():
    _load()
    return list(_video_store.values())


@router.get("/{video_id}", response_model=VideoMetadata)
def get_video(video_id: str):
    _load()
    return _v404(video_id)


@router.delete("/{video_id}", status_code=204)
def delete_video(video_id: str):
    _load()
    meta = _v404(video_id)
    Path(meta.file_path).unlink(missing_ok=True)
    shutil.rmtree(settings.frames_dir / video_id, ignore_errors=True)
    _video_store.pop(video_id, None)
    _frame_store.pop(video_id, None)
    db.delete("videos", "video_id", video_id)
    db.delete("frames", "video_id", video_id)


# ── Frame extraction ──────────────────────────────────────────────────────────

@router.post("/{video_id}/extract", response_model=FrameExtractionResult)
def extract_frames(
    video_id: str,
    mode: Optional[Literal["every_frame","every_second","every_n_frames","frames_per_second"]] = Query(None),
    every_n: Optional[int] = Query(None, ge=1),
    frame_count: Optional[int] = Query(None, ge=1),
    frames_per_second: Optional[int] = Query(None, ge=1),
):
    _load()
    meta = _v404(video_id)
    meta.status = "processing"
    meta.processing_error = None
    db.save("videos", "video_id", video_id, meta)
    try:
        result = frame_service.extract_frames(
            meta,
            mode=mode,
            every_n=every_n,
            frame_count=frame_count,
            frames_per_second=frames_per_second,
        )
    except Exception as exc:
        meta.status = "failed"
        meta.processing_error = str(getattr(exc, "detail", exc))
        db.save("videos", "video_id", video_id, meta)
        raise
    _frame_store[video_id] = result
    if not db.save("frames", "video_id", video_id, result):
        meta.status = "failed"
        meta.processing_error = "Frame metadata could not be saved to MongoDB."
        db.save("videos", "video_id", video_id, meta)
        raise HTTPException(503, "Frame extraction completed, but metadata could not be persisted.")
    meta.status = "completed"
    meta.processing_error = None
    db.save("videos", "video_id", video_id, meta)
    return result


@router.get("/{video_id}/frames", response_model=FrameExtractionResult)
def list_frames(video_id: str):
    _load()
    _v404(video_id)
    r = _frame_store.get(video_id)
    if not r:
        raise HTTPException(404, "No frames extracted yet. Call POST /extract first.")
    return r


@router.get("/{video_id}/frames/{frame_index}/image")
def serve_frame_image(video_id: str, frame_index: int):
    _load()
    _v404(video_id)
    r = _frame_store.get(video_id)
    if not r:
        raise HTTPException(404, "Frames not extracted yet.")
    if frame_index < 0 or frame_index >= len(r.frames):
        raise HTTPException(404, f"frame_index {frame_index} out of range.")
    p = Path(r.frames[frame_index].file_path)
    if not p.exists():
        raise HTTPException(404, f"Frame file missing: {p}")
    return FileResponse(str(p), media_type="image/jpeg")


# ── Annotated video ───────────────────────────────────────────────────────────

@router.post("/{video_id}/annotated-video")
def create_annotated_video(video_id: str):
    from app.api.routes.tracking import _tracking_store, _load as _tload
    from app.services.annotated_video_service import build_annotated_video
    _load(); _tload()
    video = _v404(video_id)
    tracking = _tracking_store.get(video_id)
    if not tracking:
        raise HTTPException(400, "Run tracking first.")
    out = build_annotated_video(video, tracking)
    return {"video_id": video_id, "output_path": str(out),
            "file_size_mb": round(out.stat().st_size/1024/1024, 2),
            "message": "Annotated video created."}


@router.get("/{video_id}/annotated-video")
def download_annotated_video(video_id: str):
    _load()
    candidate = settings.annotated_dir / f"{video_id}_annotated.mp4"
    if not candidate.exists():
        raise HTTPException(404, "Annotated video not built yet. Call POST /annotated-video first.")
    return FileResponse(str(candidate), media_type="video/mp4",
                        filename=f"{video_id}_annotated.mp4")


def _v404(video_id: str) -> VideoMetadata:
    m = _video_store.get(video_id)
    if not m:
        raise HTTPException(404, f"Video '{video_id}' not found.")
    return m
