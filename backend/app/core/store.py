"""
Lightweight disk-backed store.

Saves and loads Pydantic models as JSON files under  storage/state/.
This keeps the pipeline state alive across server restarts without
requiring MongoDB to be running.

Usage:
    store.save("videos", video_id, video_metadata_obj)
    obj = store.load("videos", video_id, VideoMetadata)
    all_objs = store.load_all("videos", VideoMetadata)
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Type, TypeVar

from pydantic import BaseModel

from app.core.config import settings

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

_STATE_DIR = settings.storage_root / "state"


def _dir(namespace: str) -> Path:
    p = _STATE_DIR / namespace
    p.mkdir(parents=True, exist_ok=True)
    return p


def save(namespace: str, key: str, obj: BaseModel) -> None:
    """Serialise *obj* to  storage/state/<namespace>/<key>.json"""
    try:
        path = _dir(namespace) / f"{key}.json"
        path.write_text(obj.model_dump_json(), encoding="utf-8")
    except Exception as exc:
        logger.warning("store.save failed (%s/%s): %s", namespace, key, exc)


def load(namespace: str, key: str, model: Type[T]) -> T | None:
    """Load a single object; returns None if not found."""
    try:
        path = _dir(namespace) / f"{key}.json"
        if not path.exists():
            return None
        return model.model_validate_json(path.read_text(encoding="utf-8"))
    except Exception as exc:
        logger.warning("store.load failed (%s/%s): %s", namespace, key, exc)
        return None


def load_all(namespace: str, model: Type[T]) -> dict[str, T]:
    """Load every object in a namespace; returns {key: obj}."""
    result: dict[str, T] = {}
    for path in _dir(namespace).glob("*.json"):
        key = path.stem
        obj = load(namespace, key, model)
        if obj is not None:
            result[key] = obj
    return result


def delete(namespace: str, key: str) -> None:
    try:
        (_dir(namespace) / f"{key}.json").unlink(missing_ok=True)
    except Exception:
        pass
