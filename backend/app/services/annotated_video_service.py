"""
Annotated Video Service
========================
Burns tracking bounding boxes and IDs onto every frame of the original video
and encodes the result as an MP4 using OpenCV VideoWriter.

Output path:  storage/annotated_frames/<video_id>_annotated.mp4

Strategy
---------
We read the original video frame-by-frame with cv2.VideoCapture.
For each frame we look up whether that frame_number has tracking results.
If it does, we draw the boxes.  If not (i.e. it was not an extracted frame),
we write the original frame unmodified so the output video has the same
duration and FPS as the input.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Optional

import cv2

from app.core.config import settings
from app.models.tracking import VideoTrackingSummary
from app.models.video import VideoMetadata

logger = logging.getLogger(__name__)


# Re-use the same colour helper from tracking_service
def _track_colour(track_id: int) -> tuple[int, int, int]:
    import hashlib
    h = int(hashlib.md5(str(track_id).encode()).hexdigest(), 16)
    r = (h & 0xFF0000) >> 16
    g = (h & 0x00FF00) >> 8
    b = h & 0x0000FF
    if r + g + b < 180:
        r, g, b = min(r + 80, 255), min(g + 80, 255), min(b + 80, 255)
    return (b, g, r)


def build_annotated_video(
    video: VideoMetadata,
    tracking: VideoTrackingSummary,
    output_path: Optional[Path] = None,
) -> Path:
    """
    Read the original video, overlay tracking results on every frame,
    and write an annotated MP4.

    Returns the path to the output file.
    """
    if output_path is None:
        output_path = settings.annotated_dir / f"{video.video_id}_annotated.mp4"

    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Build a lookup: frame_number → list of (track_id, x1,y1,x2,y2, conf)
    frame_lookup: dict[int, list[tuple]] = {}
    for fr in tracking.frame_results:
        boxes = []
        for tp in fr.tracked_persons:
            boxes.append((tp.track_id, tp.x1, tp.y1, tp.x2, tp.y2, tp.confidence))
        frame_lookup[fr.frame_number] = boxes

    cap = cv2.VideoCapture(video.file_path)
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video: {video.file_path}")

    fps = video.fps
    w = video.width
    h = video.height

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(output_path), fourcc, fps, (w, h))

    t0 = time.perf_counter()
    frame_num = 0
    written = 0

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        boxes = frame_lookup.get(frame_num, [])
        for track_id, x1, y1, x2, y2, conf in boxes:
            colour = _track_colour(track_id)
            cv2.rectangle(frame, (int(x1), int(y1)), (int(x2), int(y2)), colour, 2)
            label = f"ID:{track_id} {conf:.2f}"
            font = cv2.FONT_HERSHEY_SIMPLEX
            scale, thick = 0.55, 1
            (lw, lh), bl = cv2.getTextSize(label, font, scale, thick)
            ly = max(int(y1) - 6, lh + bl)
            cv2.rectangle(frame, (int(x1), ly - lh - bl), (int(x1) + lw, ly), colour, cv2.FILLED)
            cv2.putText(frame, label, (int(x1), ly - bl), font, scale, (0, 0, 0), thick, cv2.LINE_AA)

        # Burn frame number and timestamp onto every frame
        ts = frame_num / fps if fps > 0 else 0.0
        hh, mm, ss = int(ts // 3600), int((ts % 3600) // 60), int(ts % 60)
        stamp = f"Frame {frame_num}  {hh:02d}:{mm:02d}:{ss:02d}"
        cv2.putText(frame, stamp, (8, h - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)

        writer.write(frame)
        frame_num += 1
        written += 1

    cap.release()
    writer.release()

    elapsed = round(time.perf_counter() - t0, 2)
    size_mb = round(output_path.stat().st_size / 1024 / 1024, 2)
    logger.info(
        "Annotated video written | %s | %d frames | %.2fs | %.2f MB",
        output_path.name, written, elapsed, size_mb,
    )
    return output_path
