"""
Pydantic models for face detection and recognition.
"""
from __future__ import annotations
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class FaceLocation(BaseModel):
    x: int
    y: int
    w: int
    h: int


class FaceResult(BaseModel):
    face_id: str
    frame_number: int
    frame_index: int
    timestamp_seconds: float
    timestamp_hms: str
    location: FaceLocation
    label: str          # "Known: Alice" | "Unknown" | "Unavailable"
    confidence: float   # match confidence 0-1 (1 = no enrolled faces)
    person_name: Optional[str] = None


class FrameFaceResult(BaseModel):
    frame_id: str
    video_id: str
    frame_number: int
    frame_index: int
    timestamp_seconds: float
    timestamp_hms: str
    frame_file: str
    annotated_file: Optional[str] = None
    face_count: int
    faces: list[FaceResult]


class EnrolledPerson(BaseModel):
    person_id: str
    name: str
    image_path: str
    enrolled_at: datetime = Field(default_factory=datetime.utcnow)


class VideoFaceSummary(BaseModel):
    video_id: str
    original_filename: str
    total_frames_processed: int
    frames_with_faces: int
    total_faces_detected: int
    known_faces: int
    unknown_faces: int
    enrolled_persons: list[str]
    processing_time_seconds: float
    frame_results: list[FrameFaceResult]
    message: str = "Face processing completed."
