"""
Phase 1-3 pipeline smoke-test
==============================
Tests the full chain:  video upload → validation → metadata → frame extraction

Run from the backend/ directory:
    pytest tests/test_pipeline.py -v

The test creates a tiny synthetic MP4 (OpenCV-generated) so no real video
file is needed.  All files are written to the configured storage directories
and cleaned up after each test.
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.config import settings

client = TestClient(app)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_test_video(path: Path, fps: int = 25, seconds: int = 2) -> Path:
    """
    Write a minimal valid MP4 to *path* using OpenCV.
    Frames contain a simple coloured rectangle so the file is non-trivial.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    width, height = 320, 240
    writer = cv2.VideoWriter(str(path), fourcc, float(fps), (width, height))
    total = fps * seconds
    for i in range(total):
        frame = np.zeros((height, width, 3), dtype=np.uint8)
        colour = (int(i * 255 / total), 100, 200)
        cv2.rectangle(frame, (20, 20), (300, 220), colour, -1)
        cv2.putText(
            frame, f"Frame {i}", (30, 130),
            cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2,
        )
        writer.write(frame)
    writer.release()
    assert path.exists() and path.stat().st_size > 0, "VideoWriter produced an empty file"
    return path


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def test_video_path(tmp_path_factory):
    """Create a small synthetic MP4 once for all tests in this module."""
    p = tmp_path_factory.mktemp("vids") / "test_video.mp4"
    _make_test_video(p, fps=25, seconds=2)
    yield p


@pytest.fixture(autouse=True)
def cleanup_storage():
    """Remove any video/frame directories created during a test run."""
    yield
    # Clean extracted_frames sub-dirs created during tests
    for d in settings.frames_dir.iterdir() if settings.frames_dir.exists() else []:
        if d.is_dir():
            shutil.rmtree(d, ignore_errors=True)
    # Clean uploaded test videos
    for f in settings.videos_dir.glob("VIDEO_*.mp4"):
        f.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# Test: health check
# ---------------------------------------------------------------------------

def test_health():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


# ---------------------------------------------------------------------------
# Test: video upload and validation
# ---------------------------------------------------------------------------

def test_upload_valid_video(test_video_path):
    with open(test_video_path, "rb") as f:
        resp = client.post(
            "/api/videos/upload",
            files={"file": ("test_video.mp4", f, "video/mp4")},
        )
    assert resp.status_code == 201, resp.text
    data = resp.json()

    assert data["video_id"].startswith("VIDEO_")
    assert data["original_filename"] == "test_video.mp4"
    assert data["fps"] == pytest.approx(25.0, abs=1.0)
    assert data["width"] == 320
    assert data["height"] == 240
    assert data["total_frames"] == 50          # 25 fps × 2 s
    assert data["duration_seconds"] == pytest.approx(2.0, abs=0.1)
    assert data["file_size_bytes"] > 0


def test_upload_invalid_extension(tmp_path):
    bad = tmp_path / "not_a_video.txt"
    bad.write_text("hello")
    with open(bad, "rb") as f:
        resp = client.post(
            "/api/videos/upload",
            files={"file": ("not_a_video.txt", f, "text/plain")},
        )
    assert resp.status_code == 400
    assert "Unsupported file type" in resp.json()["detail"]


def test_upload_corrupt_video(tmp_path):
    bad = tmp_path / "corrupt.mp4"
    bad.write_bytes(b"\x00\x01\x02\x03corrupt data")
    with open(bad, "rb") as f:
        resp = client.post(
            "/api/videos/upload",
            files={"file": ("corrupt.mp4", f, "video/mp4")},
        )
    assert resp.status_code == 422
    assert "OpenCV" in resp.json()["detail"]


# ---------------------------------------------------------------------------
# Test: get / list videos
# ---------------------------------------------------------------------------

def test_list_and_get_video(test_video_path):
    # Upload first
    with open(test_video_path, "rb") as f:
        up = client.post(
            "/api/videos/upload",
            files={"file": ("test_video.mp4", f, "video/mp4")},
        )
    video_id = up.json()["video_id"]

    # List
    resp = client.get("/api/videos/")
    assert resp.status_code == 200
    ids = [v["video_id"] for v in resp.json()]
    assert video_id in ids

    # Get individual
    resp = client.get(f"/api/videos/{video_id}")
    assert resp.status_code == 200
    assert resp.json()["video_id"] == video_id


def test_get_nonexistent_video():
    resp = client.get("/api/videos/VIDEO_DOESNOTEXIST")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Test: frame extraction – every_second
# ---------------------------------------------------------------------------

def test_extract_frames_every_second(test_video_path):
    with open(test_video_path, "rb") as f:
        up = client.post(
            "/api/videos/upload",
            files={"file": ("test_video.mp4", f, "video/mp4")},
        )
    video_id = up.json()["video_id"]

    resp = client.post(f"/api/videos/{video_id}/extract?mode=every_second")
    assert resp.status_code == 200, resp.text
    data = resp.json()

    # 2-second video at 25 fps → 2 frames extracted (one per second)
    assert data["frames_extracted"] == 2
    assert data["extraction_mode"] == "every_second"
    assert data["total_frames_in_video"] == 50

    frames = data["frames"]
    assert len(frames) == 2

    # Check first frame
    f0 = frames[0]
    assert f0["frame_number"] == 0
    assert f0["frame_index"] == 0
    assert f0["timestamp_seconds"] == pytest.approx(0.0, abs=0.01)
    assert f0["timestamp_hms"] == "00:00:00.000"
    assert f0["width"] == 320
    assert f0["height"] == 240
    assert Path(f0["file_path"]).exists()
    assert f0["filename"] == "frame_0001.jpg"

    # Check second frame
    f1 = frames[1]
    assert f1["frame_number"] == 25
    assert f1["frame_index"] == 1
    assert f1["timestamp_seconds"] == pytest.approx(1.0, abs=0.05)
    assert Path(f1["file_path"]).exists()


# ---------------------------------------------------------------------------
# Test: frame extraction – every_frame
# ---------------------------------------------------------------------------

def test_extract_frames_every_frame(test_video_path):
    with open(test_video_path, "rb") as f:
        up = client.post(
            "/api/videos/upload",
            files={"file": ("test_video.mp4", f, "video/mp4")},
        )
    video_id = up.json()["video_id"]

    resp = client.post(f"/api/videos/{video_id}/extract?mode=every_frame")
    assert resp.status_code == 200
    data = resp.json()
    assert data["frames_extracted"] == 50


# ---------------------------------------------------------------------------
# Test: frame extraction – every_n_frames
# ---------------------------------------------------------------------------

def test_extract_frames_every_n(test_video_path):
    with open(test_video_path, "rb") as f:
        up = client.post(
            "/api/videos/upload",
            files={"file": ("test_video.mp4", f, "video/mp4")},
        )
    video_id = up.json()["video_id"]

    resp = client.post(
        f"/api/videos/{video_id}/extract?mode=every_n_frames&every_n=10"
    )
    assert resp.status_code == 200
    data = resp.json()
    # frames 0, 10, 20, 30, 40 → 5 frames
    assert data["frames_extracted"] == 5


def test_extract_frames_mode_is_saved_for_preview(test_video_path):
    with open(test_video_path, "rb") as f:
        up = client.post(
            "/api/videos/upload",
            files={"file": ("test_video.mp4", f, "video/mp4")},
        )
    video_id = up.json()["video_id"]

    extracted = client.post(
        f"/api/videos/{video_id}/extract?mode=every_n_frames&every_n=7"
    )
    assert extracted.status_code == 200, extracted.text
    result = extracted.json()

    # 50 frames at step 7: frame numbers 0, 7, ..., 49.
    assert result["frames_extracted"] == 8
    assert result["extraction_mode"] == "every_n_frames"
    assert result["frames"][-1]["frame_number"] == 49

    saved = client.get(f"/api/videos/{video_id}/frames")
    assert saved.status_code == 200
    assert saved.json()["extraction_mode"] == "every_n_frames"
    assert saved.json()["frames_extracted"] == 8


# ---------------------------------------------------------------------------
# Test: list frames and serve frame image
# ---------------------------------------------------------------------------

def test_list_frames_and_serve_image(test_video_path):
    with open(test_video_path, "rb") as f:
        up = client.post(
            "/api/videos/upload",
            files={"file": ("test_video.mp4", f, "video/mp4")},
        )
    video_id = up.json()["video_id"]
    client.post(f"/api/videos/{video_id}/extract?mode=every_second")

    # List frames
    resp = client.get(f"/api/videos/{video_id}/frames")
    assert resp.status_code == 200
    assert resp.json()["frames_extracted"] == 2

    # Serve image
    resp = client.get(f"/api/videos/{video_id}/frames/0/image")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "image/jpeg"
    assert len(resp.content) > 0


def test_list_frames_before_extraction(test_video_path):
    with open(test_video_path, "rb") as f:
        up = client.post(
            "/api/videos/upload",
            files={"file": ("test_video.mp4", f, "video/mp4")},
        )
    video_id = up.json()["video_id"]

    resp = client.get(f"/api/videos/{video_id}/frames")
    assert resp.status_code == 404
    assert "No frames extracted" in resp.json()["detail"]


# ---------------------------------------------------------------------------
# Test: timestamp correctness
# ---------------------------------------------------------------------------

def test_frame_timestamps(test_video_path):
    with open(test_video_path, "rb") as f:
        up = client.post(
            "/api/videos/upload",
            files={"file": ("test_video.mp4", f, "video/mp4")},
        )
    video_id = up.json()["video_id"]

    resp = client.post(
        f"/api/videos/{video_id}/extract?mode=every_n_frames&every_n=5"
    )
    frames = resp.json()["frames"]  # frames 0,5,10,15,20,25,30,35,40,45 → 10

    for i, frame in enumerate(frames):
        expected_frame_no = i * 5
        expected_ts = expected_frame_no / 25.0  # 25 fps
        assert frame["frame_number"] == expected_frame_no
        assert frame["timestamp_seconds"] == pytest.approx(expected_ts, abs=0.001)
