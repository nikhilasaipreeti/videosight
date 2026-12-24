"""
Detection Service – Phase 4
=============================
Loads a YOLOv8 model once (singleton), runs inference on every extracted
frame for a video, filters to the person class only, and returns structured
detection results.

Annotated frames (bounding boxes + labels drawn on the JPEG) are written to
  storage/annotated_frames/<video_id>/frame_NNNN.jpg

Design decisions
-----------------
- Model is loaded lazily on first call and reused across requests.
- Only class 0 (person) detections are kept; all other classes are discarded.
- Confidence threshold is configurable per request (default 0.25).
- The service is fully synchronous – call it inside a FastAPI background task
  or a thread executor for large videos.
"""

from __future__ import annotations

import logging
import time
import uuid
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
from fastapi import HTTPException

from app.core.config import settings
from app.models.detection import (
    BoundingBox,
    FrameDetectionResult,
    PersonDetection,
    VideoDetectionSummary,
)
from app.models.video import FrameExtractionResult, VideoMetadata

logger = logging.getLogger(__name__)

# YOLO class index for "person"
PERSON_CLASS_ID = 0

# Default model weights – yolov8n is the smallest/fastest variant.
# Ultralytics downloads the weights automatically on first use.
DEFAULT_MODEL = "yolov8n.pt"

# ── Model singleton ──────────────────────────────────────────────────────────
_model = None
_model_name: str = ""


def _get_model(model_name: str = DEFAULT_MODEL):
    """Load (or return cached) YOLO model."""
    global _model, _model_name
    if _model is None or _model_name != model_name:
        import os
        from ultralytics import YOLO  # deferred import keeps startup fast

        # torch 2.6+ defaults weights_only=True, which blocks ultralytics
        # model classes.  We trust the official ultralytics weights.
        os.environ.setdefault("TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD", "1")

        logger.info("Loading YOLO model: %s", model_name)
        _model = YOLO(model_name)
        _model_name = model_name
        logger.info("YOLO model loaded.")
    return _model


# ── Public API ───────────────────────────────────────────────────────────────

def run_detection(
    video: VideoMetadata,
    extraction_result: FrameExtractionResult,
    confidence_threshold: float = 0.25,
    model_name: str = DEFAULT_MODEL,
) -> VideoDetectionSummary:
    """
    Run YOLOv8 person detection on all extracted frames for *video*.

    Returns a VideoDetectionSummary with per-frame and aggregate results.
    """
    if not extraction_result.frames:
        raise HTTPException(
            status_code=400,
            detail=f"No extracted frames found for video '{video.video_id}'. "
                   "Call /extract first.",
        )

    model = _get_model(model_name)
    annotated_dir = settings.annotated_dir / video.video_id
    annotated_dir.mkdir(parents=True, exist_ok=True)

    frame_results: list[FrameDetectionResult] = []
    t_start = time.perf_counter()

    for frame_meta in extraction_result.frames:
        frame_path = Path(frame_meta.file_path)
        if not frame_path.exists():
            logger.warning("Frame file missing, skipping: %s", frame_path)
            continue

        img = cv2.imread(str(frame_path))
        if img is None:
            logger.warning("cv2.imread returned None for %s", frame_path)
            continue

        detections, annotated_img = _detect_persons(
            model=model,
            img=img,
            frame_meta=frame_meta,
            video_id=video.video_id,
            confidence_threshold=confidence_threshold,
        )

        # Save annotated frame
        annotated_path = annotated_dir / frame_meta.filename
        cv2.imwrite(str(annotated_path), annotated_img, [cv2.IMWRITE_JPEG_QUALITY, 92])

        frame_results.append(
            FrameDetectionResult(
                frame_id=frame_meta.frame_id,
                video_id=video.video_id,
                frame_number=frame_meta.frame_number,
                frame_index=frame_meta.frame_index,
                timestamp_seconds=frame_meta.timestamp_seconds,
                timestamp_hms=frame_meta.timestamp_hms,
                frame_file=str(frame_path),
                annotated_file=str(annotated_path),
                person_count=len(detections),
                detections=detections,
            )
        )

    elapsed = round(time.perf_counter() - t_start, 3)

    frames_with = sum(1 for f in frame_results if f.person_count > 0)
    total_det = sum(f.person_count for f in frame_results)
    max_persons = max((f.person_count for f in frame_results), default=0)
    avg_persons = round(total_det / len(frame_results), 2) if frame_results else 0.0

    logger.info(
        "Detection done | video=%s | frames=%d | detections=%d | %.2fs",
        video.video_id, len(frame_results), total_det, elapsed,
    )

    return VideoDetectionSummary(
        video_id=video.video_id,
        original_filename=video.original_filename,
        total_frames_processed=len(frame_results),
        frames_with_persons=frames_with,
        frames_without_persons=len(frame_results) - frames_with,
        total_person_detections=total_det,
        max_persons_in_frame=max_persons,
        avg_persons_per_frame=avg_persons,
        confidence_threshold=confidence_threshold,
        model_name=model_name,
        processing_time_seconds=elapsed,
        frame_results=frame_results,
        message=(
            f"Detected {total_det} persons across "
            f"{len(frame_results)} frames in {elapsed}s."
        ),
    )


# ── Internal helpers ─────────────────────────────────────────────────────────

def _detect_persons(
    model,
    img: np.ndarray,
    frame_meta,
    video_id: str,
    confidence_threshold: float,
) -> tuple[list[PersonDetection], np.ndarray]:
    """
    Run YOLO inference on one frame image.
    Returns (list_of_person_detections, annotated_image).
    """
    results = model(img, verbose=False, conf=confidence_threshold, classes=[PERSON_CLASS_ID])

    detections: list[PersonDetection] = []
    annotated = img.copy()

    if results and results[0].boxes is not None:
        boxes = results[0].boxes
        for box in boxes:
            cls_id = int(box.cls[0].item())
            if cls_id != PERSON_CLASS_ID:
                continue

            conf = round(float(box.conf[0].item()), 4)
            x1, y1, x2, y2 = (float(v) for v in box.xyxy[0].tolist())
            w = x2 - x1
            h = y2 - y1

            bbox = BoundingBox(
                x1=round(x1, 2), y1=round(y1, 2),
                x2=round(x2, 2), y2=round(y2, 2),
                width=round(w, 2), height=round(h, 2),
                center_x=round(x1 + w / 2, 2),
                center_y=round(y1 + h / 2, 2),
            )

            detections.append(PersonDetection(
                detection_id=f"DET_{uuid.uuid4().hex[:10].upper()}",
                frame_id=frame_meta.frame_id,
                video_id=video_id,
                frame_number=frame_meta.frame_number,
                frame_index=frame_meta.frame_index,
                timestamp_seconds=frame_meta.timestamp_seconds,
                timestamp_hms=frame_meta.timestamp_hms,
                bounding_box=bbox,
                confidence=conf,
            ))

            # Draw on annotated image
            _draw_box(annotated, x1, y1, x2, y2, conf)

    return detections, annotated


def _draw_box(img: np.ndarray, x1: float, y1: float, x2: float, y2: float, conf: float) -> None:
    """Draw a green bounding box with confidence label on *img* in-place."""
    pt1 = (int(x1), int(y1))
    pt2 = (int(x2), int(y2))
    color = (0, 200, 0)          # green
    thickness = 2

    cv2.rectangle(img, pt1, pt2, color, thickness)

    label = f"person {conf:.2f}"
    font = cv2.FONT_HERSHEY_SIMPLEX
    font_scale = 0.55
    font_thickness = 1
    (lw, lh), baseline = cv2.getTextSize(label, font, font_scale, font_thickness)

    # Label background
    label_y = max(int(y1) - 6, lh + baseline)
    cv2.rectangle(
        img,
        (int(x1), label_y - lh - baseline),
        (int(x1) + lw, label_y),
        color,
        cv2.FILLED,
    )
    cv2.putText(
        img, label,
        (int(x1), label_y - baseline),
        font, font_scale, (0, 0, 0), font_thickness, cv2.LINE_AA,
    )
