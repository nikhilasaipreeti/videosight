"""
Pydantic models for person detection results (Phase 4).
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class BoundingBox(BaseModel):
    """Pixel coordinates of a detected bounding box (top-left origin)."""
    x1: float
    y1: float
    x2: float
    y2: float
    width: float
    height: float
    center_x: float
    center_y: float


class PersonDetection(BaseModel):
    """A single person detected in one frame."""
    detection_id: str
    frame_id: str
    video_id: str
    frame_number: int
    frame_index: int
    timestamp_seconds: float
    timestamp_hms: str
    bounding_box: BoundingBox
    confidence: float            # 0.0 – 1.0
    class_id: int = 0            # YOLO class 0 = person
    class_name: str = "person"


class FrameDetectionResult(BaseModel):
    """All detections for one extracted frame."""
    frame_id: str
    video_id: str
    frame_number: int
    frame_index: int
    timestamp_seconds: float
    timestamp_hms: str
    frame_file: str              # path to the original extracted frame
    annotated_file: Optional[str] = None   # path to annotated frame (drawn boxes)
    person_count: int
    detections: list[PersonDetection]


class VideoDetectionSummary(BaseModel):
    """Aggregated detection results for an entire video."""
    model_config = {"protected_namespaces": ()}

    video_id: str
    original_filename: str
    total_frames_processed: int
    frames_with_persons: int
    frames_without_persons: int
    total_person_detections: int
    max_persons_in_frame: int
    avg_persons_per_frame: float
    confidence_threshold: float
    model_name: str
    processing_time_seconds: float
    created_at: datetime = Field(default_factory=datetime.utcnow)
    frame_results: list[FrameDetectionResult]
    message: str = "Detection completed successfully."
