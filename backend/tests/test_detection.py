"""
Phase 4 detection pipeline tests
==================================
Tests the full chain:
  upload → extract → detect → results → annotated image

Uses the same synthetic MP4 helper as test_pipeline.py.
YOLOv8n weights are downloaded automatically on first run (~6 MB).

Run from backend/:
    pytest tests/test_detection.py -v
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
# Helpers / fixtures  (same synthetic video as test_pipeline.py)
# ---------------------------------------------------------------------------

def _make_test_video(path: Path, fps: int = 25, seconds: int = 2) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(path), fourcc, float(fps), (320, 240))
    for i in range(fps * seconds):
        frame = np.zeros((240, 320, 3), dtype=np.uint8)
        cv2.rectangle(frame, (20, 20), (300, 220), (0, int(i * 10 % 255), 200), -1)
        writer.write(frame)
    writer.release()
    return path


@pytest.fixture(scope="module")
def uploaded_video(tmp_path_factory):
    """Upload a synthetic video and return its video_id."""
    p = tmp_path_factory.mktemp("det_vids") / "det_test.mp4"
    _make_test_video(p)
    with open(p, "rb") as f:
        resp = client.post(
            "/api/videos/upload",
            files={"file": ("det_test.mp4", f, "video/mp4")},
        )
    assert resp.status_code == 201
    return resp.json()["video_id"]


@pytest.fixture(scope="module")
def extracted_video(uploaded_video):
    """Extract frames (every_second) for the uploaded video."""
    resp = client.post(f"/api/videos/{uploaded_video}/extract?mode=every_second")
    assert resp.status_code == 200
    return uploaded_video


@pytest.fixture(autouse=True)
def cleanup():
    yield
    for d in settings.annotated_dir.iterdir() if settings.annotated_dir.exists() else []:
        if d.is_dir():
            shutil.rmtree(d, ignore_errors=True)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_run_detection_requires_extraction(uploaded_video):
    """Running detection before extraction should return 400."""
    # Upload a fresh video without extracting
    import tempfile, os
    p = Path(tempfile.mktemp(suffix=".mp4"))
    _make_test_video(p)
    with open(p, "rb") as f:
        resp = client.post("/api/videos/upload", files={"file": ("fresh.mp4", f, "video/mp4")})
    fresh_id = resp.json()["video_id"]
    p.unlink(missing_ok=True)

    resp = client.post(f"/api/detections/{fresh_id}/run")
    assert resp.status_code == 400
    assert "extract" in resp.json()["detail"].lower()


def test_run_detection_unknown_video():
    resp = client.post("/api/detections/VIDEO_DOESNOTEXIST/run")
    assert resp.status_code == 404


def test_run_detection_success(extracted_video):
    """Detection should run without error and return a valid summary."""
    resp = client.post(
        f"/api/detections/{extracted_video}/run",
        params={"confidence": 0.25},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()

    assert data["video_id"] == extracted_video
    assert data["total_frames_processed"] == 2       # 2-second video, every_second
    assert data["total_frames_processed"] == (
        data["frames_with_persons"] + data["frames_without_persons"]
    )
    assert data["confidence_threshold"] == 0.25
    assert data["model_name"] == "yolov8n.pt"
    assert data["processing_time_seconds"] > 0
    assert isinstance(data["frame_results"], list)
    assert len(data["frame_results"]) == 2


def test_detection_summary_fields(extracted_video):
    """Summary aggregation fields must be internally consistent."""
    resp = client.post(f"/api/detections/{extracted_video}/run")
    data = resp.json()

    total_from_frames = sum(f["person_count"] for f in data["frame_results"])
    assert data["total_person_detections"] == total_from_frames

    if data["frame_results"]:
        computed_max = max(f["person_count"] for f in data["frame_results"])
        assert data["max_persons_in_frame"] == computed_max


def test_frame_result_structure(extracted_video):
    """Each FrameDetectionResult must have the required fields."""
    client.post(f"/api/detections/{extracted_video}/run")
    resp = client.get(f"/api/detections/{extracted_video}/frames/0")
    assert resp.status_code == 200
    fr = resp.json()

    assert fr["video_id"] == extracted_video
    assert fr["frame_index"] == 0
    assert "timestamp_seconds" in fr
    assert "timestamp_hms" in fr
    assert isinstance(fr["detections"], list)
    assert fr["person_count"] == len(fr["detections"])


def test_detection_bounding_box_fields(extracted_video):
    """Every PersonDetection must have a valid BoundingBox."""
    client.post(f"/api/detections/{extracted_video}/run")
    summary_resp = client.get(f"/api/detections/{extracted_video}")
    summary = summary_resp.json()

    for frame in summary["frame_results"]:
        for det in frame["detections"]:
            bb = det["bounding_box"]
            assert bb["x2"] > bb["x1"], "x2 must be right of x1"
            assert bb["y2"] > bb["y1"], "y2 must be below y1"
            assert bb["width"] == pytest.approx(bb["x2"] - bb["x1"], abs=0.1)
            assert bb["height"] == pytest.approx(bb["y2"] - bb["y1"], abs=0.1)
            assert 0.0 <= det["confidence"] <= 1.0
            assert det["class_id"] == 0
            assert det["class_name"] == "person"


def test_get_detection_summary(extracted_video):
    client.post(f"/api/detections/{extracted_video}/run")
    resp = client.get(f"/api/detections/{extracted_video}")
    assert resp.status_code == 200
    assert resp.json()["video_id"] == extracted_video


def test_get_detection_summary_not_run():
    resp = client.get("/api/detections/VIDEO_NEVERRUN")
    assert resp.status_code == 404


def test_serve_annotated_frame(extracted_video):
    """Annotated JPEG must be served as image/jpeg with non-zero body."""
    client.post(f"/api/detections/{extracted_video}/run")
    resp = client.get(f"/api/detections/{extracted_video}/frames/0/annotated")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "image/jpeg"
    assert len(resp.content) > 0


def test_annotated_frame_out_of_range(extracted_video):
    client.post(f"/api/detections/{extracted_video}/run")
    resp = client.get(f"/api/detections/{extracted_video}/frames/9999/annotated")
    assert resp.status_code == 404


def test_confidence_threshold_effect(extracted_video):
    """High confidence threshold should produce ≤ detections vs low threshold."""
    low = client.post(
        f"/api/detections/{extracted_video}/run", params={"confidence": 0.01}
    ).json()
    high = client.post(
        f"/api/detections/{extracted_video}/run", params={"confidence": 0.99}
    ).json()
    assert high["total_person_detections"] <= low["total_person_detections"]
