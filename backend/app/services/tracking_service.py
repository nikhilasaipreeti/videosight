"""
Tracking Service – Phase 5
============================
Runs YOLOv8 + ByteTrack on the extracted frames of a video.

Key responsibilities
---------------------
- Load frames from disk in order (frame_index order).
- Call model.track(persist=True) so ByteTrack maintains its internal state
  across consecutive frames.
- Collect per-frame tracked persons with their track IDs.
- Build full track histories (PersonTrack) with first/last seen, duration,
  frames_lost count.
- Detect new tracks (entry) and disappeared tracks (exit).
- Draw colour-coded bounding boxes and track-ID labels on annotated frames.
- Return a VideoTrackingSummary.

Important: ByteTrack needs frames fed sequentially and relies on the internal
state kept by persist=True.  We therefore read from disk in sorted frame_index
order rather than relying on the extraction order dict.
"""

from __future__ import annotations

import logging
import os
import time
import uuid
from collections import defaultdict
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
from fastapi import HTTPException

from app.core.config import settings
from app.models.tracking import (
    FrameTrackingResult,
    PersonTrack,
    TrackPoint,
    TrackedPerson,
    VideoTrackingSummary,
)
from app.models.video import FrameExtractionResult, VideoMetadata

logger = logging.getLogger(__name__)

PERSON_CLASS_ID = 0
DEFAULT_MODEL = "yolov8n.pt"
DEFAULT_TRACKER = "bytetrack.yaml"

# ── Colour palette for track IDs (BGR) ──────────────────────────────────────
# We generate visually distinct colours by hashing the track_id.
def _track_colour(track_id: int) -> tuple[int, int, int]:
    """Return a stable BGR colour for a given track_id."""
    import hashlib
    h = int(hashlib.md5(str(track_id).encode()).hexdigest(), 16)
    r = (h & 0xFF0000) >> 16
    g = (h & 0x00FF00) >> 8
    b = h & 0x0000FF
    # Ensure brightness: boost any very dark colours
    if r + g + b < 180:
        r, g, b = min(r + 80, 255), min(g + 80, 255), min(b + 80, 255)
    return (b, g, r)   # OpenCV is BGR


# ── Model singleton (shared with detection_service) ─────────────────────────
_model = None
_model_name: str = ""


def _get_model(model_name: str = DEFAULT_MODEL):
    global _model, _model_name
    if _model is None or _model_name != model_name:
        os.environ.setdefault("TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD", "1")
        from ultralytics import YOLO
        logger.info("Loading YOLO model for tracking: %s", model_name)
        _model = YOLO(model_name)
        _model_name = model_name
        logger.info("YOLO model loaded.")
    return _model


# ── Public API ───────────────────────────────────────────────────────────────

def run_tracking(
    video: VideoMetadata,
    extraction_result: FrameExtractionResult,
    confidence_threshold: float = 0.25,
    model_name: str = DEFAULT_MODEL,
    tracker: str = DEFAULT_TRACKER,
) -> VideoTrackingSummary:
    """
    Run YOLOv8 + ByteTrack on all extracted frames for *video*.

    Returns a VideoTrackingSummary with per-frame and per-track results.
    """
    if not extraction_result.frames:
        raise HTTPException(
            status_code=400,
            detail=f"No extracted frames for '{video.video_id}'. "
                   "Call /extract first.",
        )

    model = _get_model(model_name)
    # Tracking state belongs to one video, never to the whole process lifetime.
    # Reset Ultralytics' predictor before starting a new video sequence.
    try:
        model.predictor = None
    except Exception:
        pass
    annotated_dir = settings.annotated_dir / f"{video.video_id}_tracking"
    annotated_dir.mkdir(parents=True, exist_ok=True)

    # Sort frames by frame_index to guarantee sequential order for the tracker
    sorted_frames = sorted(extraction_result.frames, key=lambda f: f.frame_index)

    frame_results: list[FrameTrackingResult] = []

    # track_id → list of TrackPoint (built up incrementally)
    track_histories: dict[int, list[TrackPoint]] = defaultdict(list)
    # track_id → last frame_index it was seen
    last_seen: dict[int, int] = {}
    # track_ids seen in the previous frame (for new-track / lost detection)
    prev_track_ids: set[int] = set()

    t_start = time.perf_counter()

    for frame_meta in sorted_frames:
        frame_path = Path(frame_meta.file_path)
        if not frame_path.exists():
            logger.warning("Frame file missing, skipping: %s", frame_path)
            continue

        img = cv2.imread(str(frame_path))
        if img is None:
            logger.warning("cv2.imread returned None for %s", frame_path)
            continue

        # ── Run tracker ──────────────────────────────────────────────────────
        results = model.track(
            img,
            persist=True,
            tracker=tracker,
            conf=confidence_threshold,
            classes=[PERSON_CLASS_ID],
            verbose=False,
        )

        tracked_persons: list[TrackedPerson] = []
        current_track_ids: set[int] = set()
        annotated = img.copy()

        r = results[0] if results else None
        if r is not None and r.boxes is not None and r.boxes.id is not None:
            ids = r.boxes.id.int().tolist()
            confs = r.boxes.conf.tolist()
            xyxys = r.boxes.xyxy.tolist()

            for track_id, conf, xyxy in zip(ids, confs, xyxys):
                track_id = int(track_id)
                x1, y1, x2, y2 = xyxy
                w, h = x2 - x1, y2 - y1

                is_new = track_id not in last_seen
                is_lost = (not is_new) and (track_id not in prev_track_ids)

                current_track_ids.add(track_id)
                last_seen[track_id] = frame_meta.frame_index

                tp = TrackPoint(
                    frame_number=frame_meta.frame_number,
                    frame_index=frame_meta.frame_index,
                    timestamp_seconds=frame_meta.timestamp_seconds,
                    timestamp_hms=frame_meta.timestamp_hms,
                    x1=round(x1, 2), y1=round(y1, 2),
                    x2=round(x2, 2), y2=round(y2, 2),
                    confidence=round(float(conf), 4),
                )
                track_histories[track_id].append(tp)

                tracked_persons.append(TrackedPerson(
                    track_id=track_id,
                    detection_id=f"TRK_{uuid.uuid4().hex[:10].upper()}",
                    frame_number=frame_meta.frame_number,
                    frame_index=frame_meta.frame_index,
                    timestamp_seconds=frame_meta.timestamp_seconds,
                    timestamp_hms=frame_meta.timestamp_hms,
                    x1=round(x1, 2), y1=round(y1, 2),
                    x2=round(x2, 2), y2=round(y2, 2),
                    width=round(w, 2), height=round(h, 2),
                    confidence=round(float(conf), 4),
                    is_new_track=is_new,
                    is_lost=is_lost,
                ))

                _draw_tracked_box(annotated, track_id, x1, y1, x2, y2, conf)

        # Save annotated frame
        annotated_path = annotated_dir / frame_meta.filename
        cv2.imwrite(str(annotated_path), annotated, [cv2.IMWRITE_JPEG_QUALITY, 92])

        frame_results.append(FrameTrackingResult(
            frame_id=frame_meta.frame_id,
            video_id=video.video_id,
            frame_number=frame_meta.frame_number,
            frame_index=frame_meta.frame_index,
            timestamp_seconds=frame_meta.timestamp_seconds,
            timestamp_hms=frame_meta.timestamp_hms,
            frame_file=str(frame_path),
            annotated_file=str(annotated_path),
            active_tracks=len(tracked_persons),
            tracked_persons=tracked_persons,
        ))

        prev_track_ids = current_track_ids

    elapsed = round(time.perf_counter() - t_start, 3)

    # ── Build PersonTrack summaries ──────────────────────────────────────────
    person_tracks = _build_person_tracks(
        video.video_id, track_histories, last_seen, len(sorted_frames)
    )

    # ── Aggregate stats ──────────────────────────────────────────────────────
    unique = len(person_tracks)
    max_concurrent = max((f.active_tracks for f in frame_results), default=0)
    avg_dur = (
        round(sum(t.duration_seconds for t in person_tracks) / unique, 3)
        if unique else 0.0
    )

    logger.info(
        "Tracking done | video=%s | frames=%d | unique_tracks=%d | %.2fs",
        video.video_id, len(frame_results), unique, elapsed,
    )

    return VideoTrackingSummary(
        video_id=video.video_id,
        original_filename=video.original_filename,
        total_frames_processed=len(frame_results),
        total_unique_tracks=unique,
        max_concurrent_tracks=max_concurrent,
        avg_track_duration_seconds=avg_dur,
        confidence_threshold=confidence_threshold,
        model_name=model_name,
        tracker=tracker,
        processing_time_seconds=elapsed,
        frame_results=frame_results,
        person_tracks=person_tracks,
        message=(
            f"Tracked {unique} unique persons across "
            f"{len(frame_results)} frames in {elapsed}s."
        ),
    )


# ── Internal helpers ─────────────────────────────────────────────────────────

def _build_person_tracks(
    video_id: str,
    histories: dict[int, list[TrackPoint]],
    last_seen: dict[int, int],
    total_frames: int,
) -> list[PersonTrack]:
    tracks = []
    for track_id, points in sorted(histories.items()):
        if not points:
            continue
        first = points[0]
        last = points[-1]
        span = last.frame_number - first.frame_number + 1
        frames_lost = span - len(points)
        duration = round(last.timestamp_seconds - first.timestamp_seconds, 3)

        # Mark as exited if last seen before final frame
        status = "active"
        if last_seen.get(track_id, 0) < total_frames - 1:
            status = "exited"

        tracks.append(PersonTrack(
            track_id=track_id,
            video_id=video_id,
            first_frame_number=first.frame_number,
            last_frame_number=last.frame_number,
            first_timestamp_seconds=first.timestamp_seconds,
            last_timestamp_seconds=last.timestamp_seconds,
            duration_seconds=duration,
            total_frames_visible=len(points),
            frames_lost=frames_lost,
            track_points=points,
            status=status,
        ))
    return tracks


def _draw_tracked_box(
    img: np.ndarray,
    track_id: int,
    x1: float, y1: float,
    x2: float, y2: float,
    conf: float,
) -> None:
    """Draw a colour-coded bounding box + track ID label on *img* in-place."""
    colour = _track_colour(track_id)
    pt1, pt2 = (int(x1), int(y1)), (int(x2), int(y2))
    cv2.rectangle(img, pt1, pt2, colour, 2)

    label = f"ID:{track_id}  {conf:.2f}"
    font = cv2.FONT_HERSHEY_SIMPLEX
    scale, thick = 0.55, 1
    (lw, lh), baseline = cv2.getTextSize(label, font, scale, thick)
    label_y = max(int(y1) - 6, lh + baseline)

    # Filled label background
    cv2.rectangle(
        img,
        (int(x1), label_y - lh - baseline),
        (int(x1) + lw, label_y),
        colour, cv2.FILLED,
    )
    # Black text for contrast
    cv2.putText(img, label, (int(x1), label_y - baseline),
                font, scale, (0, 0, 0), thick, cv2.LINE_AA)
