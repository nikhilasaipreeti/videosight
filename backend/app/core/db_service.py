"""
MongoDB persistence helpers — fast in-memory fallback.

When MongoDB is unreachable, every operation degrades immediately to
the in-memory dict with zero blocking time.  Once MongoDB comes up
(e.g. after the user installs it), saves start persisting automatically.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional, Type, TypeVar

from pydantic import BaseModel
from pymongo.errors import PyMongoError

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)

# ── in-memory store (always used as primary cache) ────────────────────────────
_mem: Dict[str, Dict[str, Any]] = {}

# Track whether MongoDB is currently reachable (checked on first save/load)
_mongo_ok: Optional[bool] = None
_mongo_error: Optional[str] = None


def _col(name: str):
    from app.core.database import col
    return col(name)


def _check_mongo() -> bool:
    """Return True if MongoDB answers a ping within the configured timeout."""
    global _mongo_ok, _mongo_error
    if _mongo_ok is True:
        return True
    try:
        from app.core.database import get_client
        get_client().admin.command("ping")
        if not _mongo_ok:
            logger.info("MongoDB is now reachable — data will be persisted.")
        _mongo_ok = True
        _mongo_error = None
        return True
    except PyMongoError as exc:
        _mongo_ok = False
        _mongo_error = type(exc).__name__
        logger.warning("MongoDB connectivity check failed (%s): %s", _mongo_error, exc)
        return False


def last_mongo_error() -> Optional[str]:
    """Return the last MongoDB failure category without exposing credentials."""
    return _mongo_error


# ── Public API ────────────────────────────────────────────────────────────────

def save(collection: str, key_field: str, key_value: str, obj: BaseModel) -> bool:
    global _mongo_ok, _mongo_error
    doc = obj.model_dump(mode="json")
    doc["_key"] = key_value
    _mem.setdefault(collection, {})[key_value] = doc
    if not _check_mongo():
        return False
    try:
        result = _col(collection).replace_one({key_field: key_value}, doc, upsert=True)
        if not result.acknowledged:
            _mongo_error = "UnacknowledgedWrite"
            return False
        _mongo_error = None
        logger.debug("Saved %s/%s to MongoDB.", collection, key_value)
        return True
    except PyMongoError as exc:
        _mongo_error = type(exc).__name__
        logger.error("MongoDB save failed (%s/%s, %s): %s", collection, key_value, _mongo_error, exc)
        _mongo_ok = None
        return False


def find_by_field(collection: str, field: str, value: str, model: Type[T]) -> Optional[T]:
    """Find and validate one document without exposing Mongo internals."""
    if _check_mongo():
        try:
            doc = _col(collection).find_one({field: value}, {"_id": 0})
            if doc:
                return model.model_validate(doc)
        except (PyMongoError, Exception):
            pass
    for doc in _mem.get(collection, {}).values():
        if doc.get(field) == value:
            try:
                return model.model_validate(doc)
            except Exception:
                pass
    return None


def load(collection: str, key_field: str, key_value: str, model: Type[T]) -> Optional[T]:
    # Hit in-memory first (fast path)
    cached = _mem.get(collection, {}).get(key_value)
    if cached:
        return model.model_validate(cached)
    # Try MongoDB
    if _check_mongo():
        try:
            doc = _col(collection).find_one({key_field: key_value}, {"_id": 0})
            if doc:
                _mem.setdefault(collection, {})[key_value] = doc
                return model.model_validate(doc)
        except PyMongoError:
            pass
    return None


def load_all(collection: str, key_field: str, model: Type[T]) -> Dict[str, T]:
    result: Dict[str, T] = {}

    # Try MongoDB (non-blocking — skip if unreachable)
    if _check_mongo():
        try:
            for doc in _col(collection).find({}, {"_id": 0}):
                k = doc.get(key_field) or doc.get("_key")
                if k:
                    try:
                        obj = model.model_validate(doc)
                        result[k] = obj
                        _mem.setdefault(collection, {})[k] = doc
                    except Exception:
                        pass
            return result
        except PyMongoError:
            pass

    # Fallback: return whatever is in memory
    for k, doc in _mem.get(collection, {}).items():
        try:
            result[k] = model.model_validate(doc)
        except Exception:
            pass
    return result


def delete(collection: str, key_field: str, key_value: str) -> None:
    _mem.get(collection, {}).pop(key_value, None)
    if _check_mongo():
        try:
            _col(collection).delete_many({key_field: key_value})
        except PyMongoError:
            pass
