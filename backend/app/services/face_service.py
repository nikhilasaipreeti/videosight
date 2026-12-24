"""
Face Detection & Recognition Service
======================================
Uses only OpenCV built-ins — no external model downloads, no dlib.

Face detection  → Haar cascade (haarcascade_frontalface_default.xml)
Face recognition → LBPH recognizer trained on enrolled face crops

Enrollment
-----------
Call enroll_person(name, image_path) to register a person.
Their face is detected in the supplied image, the crop is added to the
LBPH trainer, and the model is retrained.

Recognition
-----------
run_face_processing(video, extraction_result) processes every extracted
frame: detects faces, runs the LBPH recognizer (if trained), labels each
face Known/Unknown/Unavailable, draws coloured boxes, and saves annotated
frames to storage/annotated_frames/<video_id>_faces/.
"""
from __future__ import annotations

import logging
import os
import shutil
import time
import uuid
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
from fastapi import HTTPException

from app.core.config import settings
from app.models.face import (
    EnrolledPerson, FaceLocation, FaceResult,
    FrameFaceResult, VideoFaceSummary,
)
from app.models.video import FrameExtractionResult, VideoMetadata
from app.services.frame_service import _seconds_to_hms

logger = logging.getLogger(__name__)

# ── Paths ────────────────────────────────────────────────────────────────────
# OpenCV's C++ layer cannot open files whose path contains non-ASCII
# characters (Vietnamese "Tài liệu" in this machine's home directory).
# Copy the cascade XML to storage/ (always ASCII-safe) on first use.
_CASCADE_SRC  = Path(cv2.__file__).parent / "data" / "haarcascade_frontalface_default.xml"
_CASCADE_PATH = str(settings.storage_root / "haarcascade_frontalface_default.xml")

def _ensure_cascade() -> None:
    """Copy cascade XML to storage/ if not already there."""
    dst = Path(_CASCADE_PATH)
    if not dst.exists():
        shutil.copy2(str(_CASCADE_SRC), str(dst))

_ensure_cascade()

_ENROLLED_DIR  = settings.storage_root / "enrolled_faces"
_MODEL_PATH    = settings.storage_root / "lbph_model.yml"
_ENROLLED_DIR.mkdir(parents=True, exist_ok=True)

# ── State ─────────────────────────────────────────────────────────────────────
_detector: Optional[cv2.CascadeClassifier] = None
_recognizer: Optional[cv2.face.LBPHFaceRecognizer] = None   # type: ignore[attr-defined]
_label_map: dict[int, str] = {}   # label_int → person name
_enrolled: list[EnrolledPerson] = []


# ── Detector singleton ────────────────────────────────────────────────────────
def _get_detector() -> cv2.CascadeClassifier:
    global _detector
    if _detector is None:
        _detector = cv2.CascadeClassifier(_CASCADE_PATH)
        if _detector.empty():
            raise RuntimeError(f"Could not load cascade from {_CASCADE_PATH}")
        logger.info("Haar cascade loaded.")
    return _detector


# ── Enrollment ────────────────────────────────────────────────────────────────
def enroll_person(name: str, image_path: str) -> EnrolledPerson:
    """
    Detect the face in image_path, crop it, store it, and retrain LBPH.
    Raises HTTPException if no face is found.
    """
    img = cv2.imread(image_path)
    if img is None:
        raise HTTPException(status_code=400, detail=f"Cannot read image: {image_path}")

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    det  = _get_detector()
    faces = det.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60))

    if len(faces) == 0:
        raise HTTPException(status_code=422, detail=f"No face detected in {image_path}.")

    x, y, w, h = faces[0]
    crop = cv2.resize(gray[y:y+h, x:x+w], (100, 100))

    person_id = f"PERSON_{uuid.uuid4().hex[:8].upper()}"
    crop_path = _ENROLLED_DIR / f"{person_id}.jpg"
    cv2.imwrite(str(crop_path), crop)

    ep = EnrolledPerson(person_id=person_id, name=name, image_path=str(crop_path))
    _enrolled.append(ep)
    _retrain_recognizer()

    logger.info("Enrolled '%s' as %s", name, person_id)
    return ep


def list_enrolled() -> list[EnrolledPerson]:
    return _enrolled


def _retrain_recognizer() -> None:
    global _recognizer, _label_map
    if not _enrolled:
        _recognizer = None
        _label_map  = {}
        return

    faces, labels = [], []
    _label_map = {}

    for idx, ep in enumerate(_enrolled):
        img = cv2.imread(ep.image_path, cv2.IMREAD_GRAYSCALE)
        if img is None:
            continue
        faces.append(cv2.resize(img, (100, 100)))
        labels.append(idx)
        _label_map[idx] = ep.name

    if not faces:
        return

    _recognizer = cv2.face.LBPHFaceRecognizer_create()
    _recognizer.train(faces, np.array(labels))
    _recognizer.write(str(_MODEL_PATH))
    logger.info("LBPH recognizer retrained on %d person(s).", len(_label_map))


# ── Main processing ───────────────────────────────────────────────────────────
def run_face_processing(
    video: VideoMetadata,
    extraction_result: FrameExtractionResult,
) -> VideoFaceSummary:
    if not extraction_result.frames:
        raise HTTPException(status_code=400, detail="No extracted frames. Run /extract first.")

    det = _get_detector()
    annotated_dir = settings.annotated_dir / f"{video.video_id}_faces"
    annotated_dir.mkdir(parents=True, exist_ok=True)

    frame_results: list[FrameFaceResult] = []
    t0 = time.perf_counter()
    total_known = total_unknown = 0

    for fm in extraction_result.frames:
        fp = Path(fm.file_path)
        if not fp.exists():
            continue

        img = cv2.imread(str(fp))
        if img is None:
            continue

        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        raw_faces = det.detectMultiScale(
            gray, scaleFactor=1.1, minNeighbors=5, minSize=(40, 40)
        )

        faces_out: list[FaceResult] = []
        annotated = img.copy()

        for (x, y, w, h) in (raw_faces if len(raw_faces) else []):
            crop = cv2.resize(gray[y:y+h, x:x+w], (100, 100))
            label, confidence, person_name = _recognise(crop)

            if label == "Known":
                total_known += 1
                colour = (0, 200, 0)
            elif label == "Unknown":
                total_unknown += 1
                colour = (0, 0, 220)
            else:
                colour = (100, 100, 100)

            # Draw face box (thinner, blue-ish for face vs green for person)
            cv2.rectangle(annotated, (x, y), (x+w, y+h), colour, 2)
            tag = person_name if person_name else label
            cv2.putText(annotated, tag, (x, y - 6),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, colour, 1, cv2.LINE_AA)

            faces_out.append(FaceResult(
                face_id=f"FACE_{uuid.uuid4().hex[:8].upper()}",
                frame_number=fm.frame_number,
                frame_index=fm.frame_index,
                timestamp_seconds=fm.timestamp_seconds,
                timestamp_hms=fm.timestamp_hms,
                location=FaceLocation(x=x, y=y, w=w, h=h),
                label=f"Known: {person_name}" if person_name else label,
                confidence=round(confidence, 4),
                person_name=person_name,
            ))

        ann_path = annotated_dir / fm.filename
        cv2.imwrite(str(ann_path), annotated, [cv2.IMWRITE_JPEG_QUALITY, 92])

        frame_results.append(FrameFaceResult(
            frame_id=fm.frame_id,
            video_id=video.video_id,
            frame_number=fm.frame_number,
            frame_index=fm.frame_index,
            timestamp_seconds=fm.timestamp_seconds,
            timestamp_hms=fm.timestamp_hms,
            frame_file=str(fp),
            annotated_file=str(ann_path),
            face_count=len(faces_out),
            faces=faces_out,
        ))

    elapsed = round(time.perf_counter() - t0, 3)
    frames_with = sum(1 for f in frame_results if f.face_count > 0)

    return VideoFaceSummary(
        video_id=video.video_id,
        original_filename=video.original_filename,
        total_frames_processed=len(frame_results),
        frames_with_faces=frames_with,
        total_faces_detected=total_known + total_unknown,
        known_faces=total_known,
        unknown_faces=total_unknown,
        enrolled_persons=[e.name for e in _enrolled],
        processing_time_seconds=elapsed,
        frame_results=frame_results,
        message=f"Detected {total_known + total_unknown} faces in {len(frame_results)} frames.",
    )


# ── Recognition helper ────────────────────────────────────────────────────────
def _recognise(crop: np.ndarray) -> tuple[str, float, Optional[str]]:
    """Return (label_str, confidence, person_name_or_None)."""
    if _recognizer is None or not _label_map:
        return "Unavailable", 1.0, None

    label_int, dist = _recognizer.predict(crop)
    # LBPH distance: lower = better. <60 → confident match.
    if dist < 60:
        name = _label_map.get(label_int, "Unknown")
        confidence = max(0.0, round(1.0 - dist / 100.0, 3))
        return "Known", confidence, name
    return "Unknown", round(1.0 - min(dist, 100) / 100.0, 3), None
