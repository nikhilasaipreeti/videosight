"""
Pydantic models for person tracking results (Phase 5).
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class TrackPoint(BaseModel):
    """Position of a tracked person in one frame."""
    frame_number: int
    frame_index: int
    timestamp_seconds: float
    timestamp_hms: str
    x1: float
    y1: float
    x2: float
    y2: float
    confidence: float


class PersonTrack(BaseModel):
    """
    Full history of one track ID across all frames where it was visible.
    """
    track_id: int
    video_id: str
    first_frame_number: int
    last_frame_number: int
    first_timestamp_seconds: float
    last_timestamp_seconds: float
    duration_seconds: float
    total_frames_visible: int
    frames_lost: int                # frames between first/last where track was absent
    track_points: list[TrackPoint]  # one entry per frame the track was active
    status: str = "active"          # "active" | "lost" | "exited"


class TrackedPerson(BaseModel):
    """One tracked detection inside a FrameTrackingResult."""
    track_id: int
    detection_id: str
    frame_number: int
    frame_index: int
    timestamp_seconds: float
    timestamp_hms: str
    x1: float
    y1: float
    x2: float
    y2: float
    width: float
    height: float
    confidence: float
    is_new_track: bool      # True if this track_id appears for the first time
    is_lost: bool           # True if track was absent previous frame (re-acquired)


class FrameTrackingResult(BaseModel):
    """All tracked persons in one frame."""
    frame_id: str
    video_id: str
    frame_number: int
    frame_index: int
    timestamp_seconds: float
    timestamp_hms: str
    frame_file: str
    annotated_file: Optional[str] = None
    active_tracks: int
    tracked_persons: list[TrackedPerson]


class VideoTrackingSummary(BaseModel):
    """Aggregated tracking results for an entire video."""
    model_config = {"protected_namespaces": ()}

    video_id: str
    original_filename: str
    total_frames_processed: int
    total_unique_tracks: int
    max_concurrent_tracks: int
    avg_track_duration_seconds: float
    confidence_threshold: float
    model_name: str
    tracker: str
    processing_time_seconds: float
    created_at: datetime = Field(default_factory=datetime.utcnow)
    frame_results: list[FrameTrackingResult]
    person_tracks: list[PersonTrack]
    message: str = "Tracking completed successfully."
