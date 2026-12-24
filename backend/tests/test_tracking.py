"""
Phase 5 tracking pipeline tests
==================================
Tests the full chain:
  upload → extract → track → results → annotated image

Uses a synthetic MP4 that contains a moving rectangle to give ByteTrack
something to follow across frames.

Run from backend/:
    pytest tests/test_tracking.py -v
"""

from __future__ import annotations

import shutil
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.config import settings

client = TestClient(app)


# ---------------------------------------------------------------------------
# Helpers / fixtures
# ---------------------------------------------------------------------------

def _make_moving_video(path: Path, fps: int = 25, seconds: int = 3) -> Path:
    """
    Synthetic video with a white rectangle that moves left → right.
    Gives ByteTrack a consistent object to track across frames.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    total = fps * seconds
    writer = cv2.VideoWriter(str(path), fourcc, float(fps), (320, 240))
    for i in range(total):
        frame = np.zeros((240, 320, 3), dtype=np.uint8)
        x = int(10 + (i / total) * 220)
        cv2.rectangle(frame, (x, 60), (x + 60, 180), (220, 220, 220), -1)
        writer.write(frame)
    writer.release()
    return path


@pytest.fixture(scope="module")
def tracked_video(tmp_path_factory):
    """Upload + extract + track a synthetic video. Returns video_id."""
    p = tmp_path_factory.mktemp("trk_vids") / "trk_test.mp4"
    _make_moving_video(p)

    # Upload
    with open(p, "rb") as f:
        up = client.post("/api/videos/upload",
                         files={"file": ("trk_test.mp4", f, "video/mp4")})
    assert up.status_code == 201
    vid = up.json()["video_id"]

    # Extract every_second (3 frames from a 3-second video)
    ex = client.post(f"/api/videos/{vid}/extract?mode=every_second")
    assert ex.status_code == 200

    # Track
    tr = client.post(f"/api/tracking/{vid}/run?confidence=0.01")
    assert tr.status_code == 200, tr.text
    return vid


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    """Clean up annotated tracking dirs after all tests in this module finish."""
    yield
    for d in (settings.annotated_dir.iterdir() if settings.annotated_dir.exists() else []):
        if d.is_dir() and "tracking" in d.name:
            shutil.rmtree(d, ignore_errors=True)


# ---------------------------------------------------------------------------
# Tests: guard / error paths
# ---------------------------------------------------------------------------

def test_track_unknown_video():
    resp = client.post("/api/tracking/VIDEO_NOBODY/run")
    assert resp.status_code == 404


def test_track_before_extraction(tmp_path):
    """Running tracking before extraction should return 400."""
    p = tmp_path / "bare.mp4"
    _make_moving_video(p)
    with open(p, "rb") as f:
        up = client.post("/api/videos/upload",
                         files={"file": ("bare.mp4", f, "video/mp4")})
    vid = up.json()["video_id"]
    resp = client.post(f"/api/tracking/{vid}/run")
    assert resp.status_code == 400
    assert "extract" in resp.json()["detail"].lower()


def test_get_summary_before_run():
    resp = client.get("/api/tracking/VIDEO_NEVERRUN")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Tests: summary structure
# ---------------------------------------------------------------------------

def test_tracking_summary_fields(tracked_video):
    resp = client.get(f"/api/tracking/{tracked_video}")
    assert resp.status_code == 200
    s = resp.json()

    assert s["video_id"] == tracked_video
    assert s["total_frames_processed"] == 3     # 3-second, every_second
    assert s["total_frames_processed"] >= 0
    assert s["total_unique_tracks"] >= 0
    assert s["max_concurrent_tracks"] >= 0
    assert s["processing_time_seconds"] > 0
    assert s["tracker"] == "bytetrack.yaml"
    assert isinstance(s["frame_results"], list)
    assert isinstance(s["person_tracks"], list)
    assert len(s["frame_results"]) == 3


def test_tracking_consistency(tracked_video):
    """unique_tracks must equal len(person_tracks); max_concurrent ≤ unique."""
    s = client.get(f"/api/tracking/{tracked_video}").json()
    assert s["total_unique_tracks"] == len(s["person_tracks"])
    assert s["max_concurrent_tracks"] <= s["total_unique_tracks"]


# ---------------------------------------------------------------------------
# Tests: frame results
# ---------------------------------------------------------------------------

def test_frame_tracking_result_fields(tracked_video):
    resp = client.get(f"/api/tracking/{tracked_video}/frames/0")
    assert resp.status_code == 200
    fr = resp.json()

    assert fr["video_id"] == tracked_video
    assert fr["frame_index"] == 0
    assert "timestamp_seconds" in fr
    assert "timestamp_hms" in fr
    assert isinstance(fr["tracked_persons"], list)
    assert fr["active_tracks"] == len(fr["tracked_persons"])


def test_frame_out_of_range(tracked_video):
    resp = client.get(f"/api/tracking/{tracked_video}/frames/9999")
    assert resp.status_code == 404


def test_tracked_person_fields(tracked_video):
    """Every TrackedPerson must have valid geometry and a positive track_id."""
    summary = client.get(f"/api/tracking/{tracked_video}").json()
    for frame in summary["frame_results"]:
        for tp in frame["tracked_persons"]:
            assert tp["track_id"] > 0
            assert tp["x2"] > tp["x1"]
            assert tp["y2"] > tp["y1"]
            assert tp["width"] == pytest.approx(tp["x2"] - tp["x1"], abs=0.5)
            assert tp["height"] == pytest.approx(tp["y2"] - tp["y1"], abs=0.5)
            assert 0.0 <= tp["confidence"] <= 1.0
            assert isinstance(tp["is_new_track"], bool)
            assert isinstance(tp["is_lost"], bool)


# ---------------------------------------------------------------------------
# Tests: person tracks
# ---------------------------------------------------------------------------

def test_list_person_tracks(tracked_video):
    resp = client.get(f"/api/tracking/{tracked_video}/tracks")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


def test_person_track_fields(tracked_video):
    tracks = client.get(f"/api/tracking/{tracked_video}/tracks").json()
    for t in tracks:
        assert t["track_id"] > 0
        assert t["video_id"] == tracked_video
        assert t["last_frame_number"] >= t["first_frame_number"]
        assert t["duration_seconds"] >= 0.0
        assert t["total_frames_visible"] >= 1
        assert t["frames_lost"] >= 0
        assert t["status"] in ("active", "exited", "lost")
        assert isinstance(t["track_points"], list)
        assert len(t["track_points"]) == t["total_frames_visible"]


def test_get_specific_track(tracked_video):
    tracks = client.get(f"/api/tracking/{tracked_video}/tracks").json()
    if not tracks:
        pytest.skip("No tracks detected in synthetic video at this confidence.")
    tid = tracks[0]["track_id"]
    resp = client.get(f"/api/tracking/{tracked_video}/tracks/{tid}")
    assert resp.status_code == 200
    assert resp.json()["track_id"] == tid


def test_get_nonexistent_track(tracked_video):
    resp = client.get(f"/api/tracking/{tracked_video}/tracks/999999")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Tests: annotated frame
# ---------------------------------------------------------------------------

def test_serve_annotated_tracking_frame(tracked_video):
    resp = client.get(f"/api/tracking/{tracked_video}/frames/0/annotated")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "image/jpeg"
    assert len(resp.content) > 0


def test_annotated_tracking_frame_out_of_range(tracked_video):
    resp = client.get(f"/api/tracking/{tracked_video}/frames/9999/annotated")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Tests: track-point timestamps
# ---------------------------------------------------------------------------

def test_track_point_timestamps(tracked_video):
    """TrackPoints must have monotonically non-decreasing timestamps."""
    tracks = client.get(f"/api/tracking/{tracked_video}/tracks").json()
    for track in tracks:
        pts = track["track_points"]
        for i in range(1, len(pts)):
            assert pts[i]["timestamp_seconds"] >= pts[i - 1]["timestamp_seconds"]
