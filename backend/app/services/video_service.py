"""
Video Service – Phase 2
=======================
Responsibilities:
  • Accept an uploaded file (UploadFile) or a path to an already-saved file.
  • Validate format, size, and readability.
  • Extract metadata via OpenCV: FPS, resolution, total frames, duration.
  • Persist the file to storage/videos/<video_id>.<ext>.
  • Return a VideoMetadata object.
"""

from __future__ import annotations

import logging
import shutil
import uuid
import hashlib
from pathlib import Path
from typing import Optional

import cv2
from fastapi import UploadFile, HTTPException

from app.core.config import settings
from app.models.video import VideoMetadata

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

async def ingest_upload(upload: UploadFile) -> VideoMetadata:
    """
    Save an uploaded file to disk and return its validated metadata.

    Raises HTTPException (400) on validation failure.
    """
    _validate_extension(upload.filename)
    allowed_types = {
        "video/mp4",
        "video/x-msvideo",
        "video/quicktime",
        "video/x-matroska",
        "application/octet-stream",
    }
    if upload.content_type and upload.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported MIME type '{upload.content_type}'.",
        )

    video_id = _new_video_id()
    ext = Path(upload.filename).suffix.lower()
    stored_filename = f"{video_id}{ext}"
    dest_path = settings.videos_dir / stored_filename

    file_size, sha256 = await _save_upload(upload, dest_path)
    _validate_size(file_size, upload.filename)

    metadata = _extract_metadata(
        video_id=video_id,
        original_filename=upload.filename,
        stored_filename=stored_filename,
        file_path=str(dest_path),
        file_size_bytes=file_size,
        source="local_upload",
        file_sha256=sha256,
    )

    logger.info(
        "Ingested upload | id=%s | %s | %.2f s | %dx%d | %.2f fps | %d frames",
        video_id,
        upload.filename,
        metadata.duration_seconds,
        metadata.width,
        metadata.height,
        metadata.fps,
        metadata.total_frames,
    )
    return metadata


def ingest_local_path(file_path: str | Path, source_url: Optional[str] = None) -> VideoMetadata:
    """
    Register a video that is already on disk (e.g. downloaded by youtube_service).

    Raises HTTPException (400) on validation failure.
    """
    path = Path(file_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"File not found: {file_path}")

    _validate_extension(path.name)
    file_size = path.stat().st_size
    _validate_size(file_size, path.name)

    video_id = _new_video_id()
    stored_filename = f"{video_id}{path.suffix.lower()}"
    dest_path = settings.videos_dir / stored_filename

    # Only copy if the file is not already inside videos_dir
    if path.resolve() != dest_path.resolve():
        shutil.copy2(path, dest_path)

    source = "youtube" if source_url else "local_upload"
    metadata = _extract_metadata(
        video_id=video_id,
        original_filename=path.name,
        stored_filename=stored_filename,
        file_path=str(dest_path),
        file_size_bytes=file_size,
        source=source,
        source_url=source_url,
        file_sha256=None,
    )

    logger.info(
        "Ingested local path | id=%s | %s | source=%s",
        video_id,
        path.name,
        source,
    )
    return metadata


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _new_video_id() -> str:
    return f"VIDEO_{uuid.uuid4().hex[:12].upper()}"


def _validate_extension(filename: str) -> None:
    ext = Path(filename).suffix.lower()
    if ext not in settings.allowed_video_extensions:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported file type '{ext}'. "
                f"Allowed: {', '.join(settings.allowed_video_extensions)}"
            ),
        )


def _validate_size(size_bytes: int, filename: str) -> None:
    limit = settings.max_video_size_mb * 1024 * 1024
    if size_bytes <= 0:
        raise HTTPException(status_code=400, detail=f"File '{filename}' is empty.")
    if size_bytes > limit:
        raise HTTPException(
            status_code=400,
            detail=(
                f"File '{filename}' is {size_bytes / 1024 / 1024:.1f} MB, "
                f"which exceeds the {settings.max_video_size_mb} MB limit."
            ),
        )


async def _save_upload(upload: UploadFile, dest: Path) -> tuple[int, str]:
    """Stream the upload to disk and return the file size in bytes."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    written = 0
    digest = hashlib.sha256()
    try:
        with open(dest, "wb") as f:
            while chunk := await upload.read(1024 * 1024):  # 1 MB chunks
                f.write(chunk)
                digest.update(chunk)
                written += len(chunk)
    except Exception as exc:
        dest.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=f"Failed to save file: {exc}") from exc
    return written, digest.hexdigest()


def _extract_metadata(
    video_id: str,
    original_filename: str,
    stored_filename: str,
    file_path: str,
    file_size_bytes: int,
    source: str,
    source_url: Optional[str] = None,
    file_sha256: Optional[str] = None,
) -> VideoMetadata:
    """
    Open the video with OpenCV and pull out technical metadata.
    Raises HTTPException (422) if the file cannot be read as a video.
    """
    cap = cv2.VideoCapture(file_path)
    if not cap.isOpened():
        Path(file_path).unlink(missing_ok=True)
        raise HTTPException(
            status_code=422,
            detail=f"OpenCV could not open '{original_filename}'. "
                   "The file may be corrupt or in an unsupported codec.",
        )

    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 0.0
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        duration = total_frames / fps if fps > 0 else 0.0
    finally:
        cap.release()

    if fps <= 0 or total_frames <= 0 or width <= 0 or height <= 0:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Video '{original_filename}' has invalid properties "
                f"(fps={fps}, frames={total_frames}, {width}x{height}). "
                "It may be corrupt or empty."
            ),
        )

    ext = Path(original_filename).suffix.lstrip(".").lower()

    return VideoMetadata(
        video_id=video_id,
        original_filename=original_filename,
        stored_filename=stored_filename,
        file_path=file_path,
        file_size_bytes=file_size_bytes,
        format=ext,
        fps=round(fps, 4),
        width=width,
        height=height,
        total_frames=total_frames,
        duration_seconds=round(duration, 3),
        source=source,
        source_url=source_url,
        file_sha256=file_sha256,
    )
