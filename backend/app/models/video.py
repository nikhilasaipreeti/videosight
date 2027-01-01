"""
Pydantic models for video and frame data.

These are used for API request/response validation and for the shapes
stored in MongoDB (minus the ObjectId, which is added by the DB layer).
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Video models
# ---------------------------------------------------------------------------

class VideoMetadata(BaseModel):
    """Metadata extracted from a video file by OpenCV."""
    video_id: str
    original_filename: str
    stored_filename: str
    file_path: str
    file_size_bytes: int
    format: str                  # e.g. "mp4"
    fps: float
    width: int
    height: int
    total_frames: int
    duration_seconds: float
    source: str = "local_upload"  # "local_upload" | "youtube"
    source_url: Optional[str] = None
    file_sha256: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    status: str = "uploaded"     # "uploaded" | "processing" | "completed" | "failed"
    processing_error: Optional[str] = None


class VideoUploadResponse(BaseModel):
    """Returned immediately after a successful upload."""
    video_id: str
    original_filename: str
    file_size_bytes: int
    fps: float
    width: int
    height: int
    total_frames: int
    duration_seconds: float
    message: str = "Video uploaded and validated successfully."


# ---------------------------------------------------------------------------
# Frame models
# ---------------------------------------------------------------------------

class FrameMetadata(BaseModel):
    """Metadata for a single extracted frame."""
    frame_id: str
    video_id: str
    frame_number: int            # 0-based index in the original video
    frame_index: int             # sequential index among *extracted* frames
    timestamp_seconds: float     # position in the video
    timestamp_hms: str           # human-readable  HH:MM:SS.mmm
    file_path: str
    filename: str
    width: int
    height: int
    created_at: datetime = Field(default_factory=datetime.utcnow)


class FrameExtractionResult(BaseModel):
    """Summary returned after frame extraction completes."""
    video_id: str
    total_frames_in_video: int
    frames_extracted: int
    extraction_mode: str
    output_directory: str
    frames: list[FrameMetadata]
    message: str = "Frame extraction completed successfully."
