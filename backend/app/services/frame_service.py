"""
Frame Extraction Service – Phase 3
====================================
Responsibilities:
  • Open a validated video file with OpenCV.
  • Extract frames at a configurable interval:
      - every_frame   → every frame
      - every_second  → one frame per second  (uses video FPS)
      - every_n_frames → one frame every N frames
  • Number frames sequentially and compute timestamps.
  • Save JPEG files to  storage/extracted_frames/<video_id>/frame_NNNN.jpg
  • Return a FrameExtractionResult with per-frame metadata.
"""

from __future__ import annotations

import logging
import uuid
from pathlib import Path

import cv2
from fastapi import HTTPException

from app.core.config import settings
from app.models.video import FrameMetadata, FrameExtractionResult, VideoMetadata

logger = logging.getLogger(__name__)

# JPEG quality used when saving frames (0-100)
JPEG_QUALITY = 92


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def extract_frames(
    video: VideoMetadata,
    mode: str | None = None,
    every_n: int | None = None,
    frame_count: int | None = None,
    frames_per_second: int | None = None,
) -> FrameExtractionResult:
    """
    Extract frames from *video* and write them to disk.

    Parameters
    ----------
    video   : VideoMetadata returned by video_service
    mode    : override settings.frame_extraction_mode
    every_n : override settings.frame_extraction_n (only for every_n_frames)

    Returns a FrameExtractionResult with the list of FrameMetadata objects.
    """
    mode = mode or settings.frame_extraction_mode
    every_n = every_n or settings.frame_extraction_n

    if mode not in ("every_frame", "every_second", "every_n_frames", "frames_per_second"):
        raise HTTPException(
            status_code=400,
            detail=f"Unknown extraction mode '{mode}'. "
                   "Use every_frame | every_second | every_n_frames.",
        )

    # Build the output directory for this video
    output_dir = settings.frames_dir / video.video_id
    output_dir.mkdir(parents=True, exist_ok=True)
    for stale in output_dir.glob("frame_*.jpg"):
        stale.unlink(missing_ok=True)

    cap = cv2.VideoCapture(video.file_path)
    if not cap.isOpened():
        raise HTTPException(
            status_code=422,
            detail=f"OpenCV could not re-open video file: {video.file_path}",
        )

    fps = video.fps
    if fps <= 0:
        cap.release()
        raise HTTPException(status_code=422, detail="Video FPS is invalid.")
    step = _compute_step(mode, fps, every_n)

    if frame_count is not None:
        if frame_count < 1:
            raise HTTPException(status_code=400, detail="frame_count must be a positive integer.")
        frame_count = min(frame_count, video.total_frames)
        selected_indices = (
            {round(i * (video.total_frames - 1) / (frame_count - 1)) for i in range(frame_count)}
            if frame_count > 1 else {0}
        )
    elif frames_per_second is not None:
        if frames_per_second < 1:
            raise HTTPException(status_code=400, detail="frames_per_second must be a positive integer.")
        step = max(1, round(fps / frames_per_second))
        selected_indices = None
    else:
        selected_indices = None

    frames: list[FrameMetadata] = []
    frame_index = 0        # sequential counter among *extracted* frames
    frame_number = 0       # current position in the full video

    logger.info(
        "Starting extraction | video=%s | mode=%s | step=%d | total_frames=%d",
        video.video_id, mode, step, video.total_frames,
    )

    while True:
        ret, img = cap.read()
        if not ret:
            break

        should_extract = (
            frame_number in selected_indices
            if selected_indices is not None
            else frame_number % step == 0
        )
        if should_extract:
            timestamp_sec = frame_number / fps if fps > 0 else 0.0
            filename = f"frame_{frame_index + 1:04d}.jpg"
            file_path = output_dir / filename

            success = cv2.imwrite(
                str(file_path),
                img,
                [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY],
            )
            if not success:
                logger.warning("Failed to write frame %d → %s", frame_number, file_path)
                frame_number += 1
                continue

            frame_meta = FrameMetadata(
                frame_id=f"FRAME_{uuid.uuid4().hex[:10].upper()}",
                video_id=video.video_id,
                frame_number=frame_number,
                frame_index=frame_index,
                timestamp_seconds=round(timestamp_sec, 4),
                timestamp_hms=_seconds_to_hms(timestamp_sec),
                file_path=str(file_path),
                filename=filename,
                width=img.shape[1],
                height=img.shape[0],
            )
            frames.append(frame_meta)
            frame_index += 1

        frame_number += 1

    cap.release()

    if not frames:
        raise HTTPException(
            status_code=422,
            detail="No readable frames could be extracted from the video.",
        )

    logger.info(
        "Extraction complete | video=%s | extracted=%d frames → %s",
        video.video_id, len(frames), output_dir,
    )

    return FrameExtractionResult(
        video_id=video.video_id,
        total_frames_in_video=video.total_frames,
        frames_extracted=len(frames),
        extraction_mode=mode,
        output_directory=str(output_dir),
        frames=frames,
        message=f"Extracted {len(frames)} frames from {video.original_filename}.",
    )


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _compute_step(mode: str, fps: float, every_n: int) -> int:
    """Return the frame-skip step for the given mode."""
    if mode == "every_frame":
        return 1
    if mode == "every_second":
        step = max(1, round(fps))
        return step
    # every_n_frames
    return max(1, every_n)


def _seconds_to_hms(seconds: float) -> str:
    """Convert a float number of seconds to HH:MM:SS.mmm string."""
    ms = int((seconds % 1) * 1000)
    total_s = int(seconds)
    h = total_s // 3600
    m = (total_s % 3600) // 60
    s = total_s % 60
    return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"
