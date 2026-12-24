"""
YouTube Download Service – Phase 2
=====================================
Uses yt-dlp to download a single video from a YouTube URL.

Important constraints
---------------------
- Only download videos you own or have explicit permission to process.
- Never bypass age-gates, login walls, or DRM.
- The URL is validated before any network call.
- The file is saved to a temporary location inside storage/videos/yt_tmp/
  and the caller (video_service.ingest_local_path) moves it to its final
  destination.
"""

from __future__ import annotations

import asyncio
import logging
import re
import uuid
from pathlib import Path

from fastapi import HTTPException

from app.core.config import settings

logger = logging.getLogger(__name__)

# Temporary staging directory for yt-dlp downloads
_YT_TMP_DIR = settings.videos_dir / "yt_tmp"

# Rough YouTube URL pattern – just enough to reject obvious non-YouTube input.
_YT_URL_RE = re.compile(
    r"^(https?://)?(www\.)?"
    r"(youtube\.com/(watch\?.*v=|shorts/|embed/)|youtu\.be/)"
    r"[A-Za-z0-9_\-]{11}",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

async def download_youtube_video(url: str) -> Path:
    """
    Validate *url* and download the best available MP4 to a staging path.

    Returns the Path to the downloaded file.
    Raises HTTPException on validation or download failure.
    """
    _validate_url(url)
    _YT_TMP_DIR.mkdir(parents=True, exist_ok=True)

    # Run the blocking yt-dlp call in a thread so the event loop stays free.
    loop = asyncio.get_event_loop()
    file_path = await loop.run_in_executor(None, _download, url)
    return file_path


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _validate_url(url: str) -> None:
    if not _YT_URL_RE.match(url):
        raise HTTPException(
            status_code=400,
            detail=(
                "The URL does not look like a valid YouTube link. "
                "Expected format: https://www.youtube.com/watch?v=XXXXXXXXXXX"
            ),
        )


def _download(url: str) -> Path:
    """
    Blocking download via yt-dlp.
    Intentionally runs in a thread (called through run_in_executor).
    """
    try:
        import yt_dlp  # imported here so the rest of the app works without it
    except ImportError as exc:
        raise HTTPException(
            status_code=500,
            detail="yt-dlp is not installed. Run: pip install yt-dlp",
        ) from exc

    uid = uuid.uuid4().hex[:8]
    output_template = str(_YT_TMP_DIR / f"yt_{uid}.%(ext)s")

    ydl_opts = {
        # Best single-file MP4 that fits in one stream; fallback to best available.
        "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
        "outtmpl": output_template,
        "quiet": True,
        "no_warnings": True,
        # Do NOT pass cookies or any auth mechanism – we only process public videos.
        "noplaylist": True,          # single video only
        "max_filesize": settings.max_video_size_mb * 1024 * 1024,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
    except yt_dlp.utils.DownloadError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"yt-dlp could not download the video: {exc}",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Unexpected error during YouTube download: {exc}",
        ) from exc

    # Locate the file yt-dlp actually wrote
    ext = info.get("ext", "mp4")
    candidate = _YT_TMP_DIR / f"yt_{uid}.{ext}"
    if candidate.exists():
        logger.info("YouTube download complete: %s", candidate)
        return candidate

    # Fallback: search for any file matching the uid prefix
    matches = list(_YT_TMP_DIR.glob(f"yt_{uid}.*"))
    if matches:
        logger.info("YouTube download complete (fallback match): %s", matches[0])
        return matches[0]

    raise HTTPException(
        status_code=500,
        detail="yt-dlp reported success but the output file was not found.",
    )
