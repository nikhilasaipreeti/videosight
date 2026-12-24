"""
Pydantic models for event extraction (Phase 6).
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class EventType(str, Enum):
    PERSON_DETECTED        = "person_detected"
    PERSON_ENTERED         = "person_entered"
    PERSON_EXITED          = "person_exited"
    TRACKING_STARTED       = "tracking_started"
    TRACKING_ENDED         = "tracking_ended"
    PERSON_TEMPORARILY_LOST = "person_temporarily_lost"
    MULTIPLE_PERSONS       = "multiple_persons"


class Event(BaseModel):
    event_id: str
    video_id: str
    event_type: EventType
    track_id: Optional[int] = None          # which track triggered the event
    frame_number: int
    frame_index: int
    timestamp_seconds: float
    timestamp_hms: str
    description: str                        # human-readable sentence
    extra: dict = Field(default_factory=dict)  # e.g. {"person_count": 3}
    created_at: datetime = Field(default_factory=datetime.utcnow)


class VideoEventSummary(BaseModel):
    video_id: str
    original_filename: str
    total_events: int
    event_counts: dict[str, int]            # EventType.value → count
    events: list[Event]
    created_at: datetime = Field(default_factory=datetime.utcnow)
    message: str = "Event extraction completed."
