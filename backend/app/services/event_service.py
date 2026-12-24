"""
Event Extraction Service
=========================
Derives structured events from a VideoTrackingSummary.

Events generated
-----------------
PERSON_DETECTED          Every frame where ≥1 person is detected.
PERSON_ENTERED           First frame a new track_id appears.
PERSON_EXITED            Frame after a track_id disappears permanently.
TRACKING_STARTED         Alias for PERSON_ENTERED (explicit tracking event).
TRACKING_ENDED           Alias for PERSON_EXITED  (explicit tracking event).
PERSON_TEMPORARILY_LOST  Track_id absent for ≥1 frame then re-appears.
MULTIPLE_PERSONS         Any frame with ≥2 concurrent active tracks.

No events are invented — every event is directly supported by the
tracking data.
"""

from __future__ import annotations

import logging
import uuid
from collections import defaultdict

from app.models.event import Event, EventType, VideoEventSummary
from app.models.tracking import VideoTrackingSummary
from app.models.video import VideoMetadata
from app.services.frame_service import _seconds_to_hms   # re-use helper

logger = logging.getLogger(__name__)


def extract_events(
    video: VideoMetadata,
    tracking: VideoTrackingSummary,
) -> VideoEventSummary:
    """
    Walk the tracking frame results and emit events.
    Returns a VideoEventSummary sorted by timestamp.
    """
    events: list[Event] = []

    # State per track_id
    last_seen_frame: dict[int, int] = {}   # track_id → last frame_index seen

    for fr in tracking.frame_results:
        active_ids = {tp.track_id for tp in fr.tracked_persons}

        # ── PERSON_DETECTED ───────────────────────────────────────────────
        if active_ids:
            events.append(_make(
                video.video_id, EventType.PERSON_DETECTED,
                track_id=None,
                frame_number=fr.frame_number,
                frame_index=fr.frame_index,
                ts=fr.timestamp_seconds,
                desc=f"{len(active_ids)} person(s) detected in frame {fr.frame_number}.",
                extra={"person_count": len(active_ids)},
            ))

        # ── MULTIPLE_PERSONS ──────────────────────────────────────────────
        if len(active_ids) >= 2:
            events.append(_make(
                video.video_id, EventType.MULTIPLE_PERSONS,
                track_id=None,
                frame_number=fr.frame_number,
                frame_index=fr.frame_index,
                ts=fr.timestamp_seconds,
                desc=f"{len(active_ids)} persons simultaneously in frame {fr.frame_number}.",
                extra={"person_count": len(active_ids)},
            ))

        for tp in fr.tracked_persons:
            tid = tp.track_id

            # ── PERSON_ENTERED / TRACKING_STARTED ─────────────────────────
            if tp.is_new_track:
                for etype, desc in [
                    (EventType.PERSON_ENTERED,
                     f"Person ID {tid} entered the scene at {fr.timestamp_hms}."),
                    (EventType.TRACKING_STARTED,
                     f"Tracking started for ID {tid} at frame {fr.frame_number}."),
                ]:
                    events.append(_make(
                        video.video_id, etype, tid,
                        fr.frame_number, fr.frame_index,
                        fr.timestamp_seconds, desc,
                    ))

            # ── PERSON_TEMPORARILY_LOST ───────────────────────────────────
            elif tp.is_lost:
                events.append(_make(
                    video.video_id, EventType.PERSON_TEMPORARILY_LOST,
                    tid, fr.frame_number, fr.frame_index,
                    fr.timestamp_seconds,
                    f"Person ID {tid} was temporarily lost and re-acquired at {fr.timestamp_hms}.",
                ))

            last_seen_frame[tid] = fr.frame_index

    # ── PERSON_EXITED / TRACKING_ENDED ────────────────────────────────────
    # A track has exited if it was last seen before the final frame_index.
    if tracking.frame_results:
        last_fi = tracking.frame_results[-1].frame_index
        # Build reverse lookup: frame_index → frame result
        fi_to_fr = {fr.frame_index: fr for fr in tracking.frame_results}

        for track in tracking.person_tracks:
            if track.last_frame_number < tracking.frame_results[-1].frame_number:
                # Find the frame result where this track was last seen
                exit_fr = fi_to_fr.get(track.track_points[-1].frame_index)
                if exit_fr is None:
                    continue
                for etype, desc in [
                    (EventType.PERSON_EXITED,
                     f"Person ID {track.track_id} exited the scene at {exit_fr.timestamp_hms}."),
                    (EventType.TRACKING_ENDED,
                     f"Tracking ended for ID {track.track_id} at frame {exit_fr.frame_number}."),
                ]:
                    events.append(_make(
                        video.video_id, etype, track.track_id,
                        exit_fr.frame_number, exit_fr.frame_index,
                        exit_fr.timestamp_seconds, desc,
                    ))

    # Sort by timestamp then by event_type for deterministic order
    events.sort(key=lambda e: (e.timestamp_seconds, e.event_type.value))

    counts: dict[str, int] = defaultdict(int)
    for ev in events:
        counts[ev.event_type.value] += 1

    logger.info(
        "Event extraction done | video=%s | total=%d events",
        video.video_id, len(events),
    )

    return VideoEventSummary(
        video_id=video.video_id,
        original_filename=video.original_filename,
        total_events=len(events),
        event_counts=dict(counts),
        events=events,
        message=f"Extracted {len(events)} events from {video.original_filename}.",
    )


# ── Helper ────────────────────────────────────────────────────────────────────

def _make(
    video_id: str,
    etype: EventType,
    track_id,
    frame_number: int,
    frame_index: int,
    ts: float,
    desc: str,
    extra: dict | None = None,
) -> Event:
    return Event(
        event_id=f"EVT_{uuid.uuid4().hex[:10].upper()}",
        video_id=video_id,
        event_type=etype,
        track_id=track_id,
        frame_number=frame_number,
        frame_index=frame_index,
        timestamp_seconds=ts,
        timestamp_hms=_seconds_to_hms(ts),
        description=desc,
        extra=extra or {},
    )
