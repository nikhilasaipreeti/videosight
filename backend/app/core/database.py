"""
MongoDB Atlas connection + collection helpers.
Uses certifi CA bundle for TLS — required for Atlas on Python 3.10/OpenSSL 1.1.x.
"""
from __future__ import annotations

import logging
from typing import Optional

import certifi
from pymongo import MongoClient, ASCENDING
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.core.config import settings

logger = logging.getLogger(__name__)

_client: Optional[MongoClient] = None
_db_ok: bool = False          # True once ping succeeds


def get_client() -> MongoClient:
    global _client
    if _client is None:
        _client = MongoClient(
            settings.mongodb_uri,
            tlsCAFile=certifi.where(),
            serverSelectionTimeoutMS=settings.mongodb_server_selection_timeout_ms,
            connectTimeoutMS=settings.mongodb_server_selection_timeout_ms,
            socketTimeoutMS=settings.mongodb_server_selection_timeout_ms,
        )
    return _client


def get_db() -> Database:
    return get_client()[settings.mongodb_db_name]


def ping_db() -> bool:
    global _db_ok
    try:
        get_client().admin.command("ping")
        _db_ok = True
        logger.info("✓ MongoDB Atlas connected — database: %s", settings.mongodb_db_name)
        _ensure_indexes()
        return True
    except PyMongoError as exc:
        _db_ok = False
        logger.warning("MongoDB not reachable: %s", exc)
        return False


def is_connected() -> bool:
    return _db_ok


def close_client() -> None:
    global _client, _db_ok
    if _client:
        _client.close()
        _client = None
    _db_ok = False


def _ensure_indexes() -> None:
    """Create indexes once on startup — idempotent."""
    try:
        db = get_db()
        db["videos"].create_index(    [("video_id", ASCENDING)], unique=True, background=True)
        db["frames"].create_index(    [("video_id", ASCENDING)], background=True)
        db["detections"].create_index([("video_id", ASCENDING)], background=True)
        db["tracking"].create_index(  [("video_id", ASCENDING)], background=True)
        db["faces"].create_index(     [("video_id", ASCENDING)], background=True)
        db["events"].create_index(    [("video_id", ASCENDING)], background=True)
    except PyMongoError as exc:
        logger.warning("Index creation skipped: %s", exc)


# ── Collection shortcuts ──────────────────────────────────────────────────────
def col(name: str):          return get_db()[name]
def videos_col():            return col("videos")
def frames_col():            return col("frames")
def detections_col():        return col("detections")
def tracking_col():          return col("tracking")
def faces_col():             return col("faces")
def events_col():            return col("events")
