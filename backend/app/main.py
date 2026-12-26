"""
FastAPI entry point.
Only videos you explicitly upload appear in the system.
All pipeline results are stored in MongoDB.
"""
from __future__ import annotations
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.core.database import close_client, ping_db
from app.api.routes.videos     import router as videos_router
from app.api.routes.detections import router as detections_router
from app.api.routes.tracking   import router as tracking_router
from app.api.routes.events     import router as events_router
from app.api.routes.faces      import router as faces_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s – %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("=== AI Video Tracking API starting ===")
    settings.ensure_storage_dirs()
    ping_db()   # connects to MongoDB; non-fatal if unreachable
    yield
    close_client()
    logger.info("=== AI Video Tracking API stopped ===")


app = FastAPI(
    title="AI Video Person Detection & Tracking",
    description="Upload a video → process → detect → track → face recognition → events → analytics",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(videos_router)
app.include_router(detections_router)
app.include_router(tracking_router)
app.include_router(events_router)
app.include_router(faces_router)

app.mount("/frames",    StaticFiles(directory=str(settings.frames_dir)),   name="frames")
app.mount("/annotated", StaticFiles(directory=str(settings.annotated_dir)),name="annotated")


@app.get("/health", tags=["System"])
def health():
    from app.core.database import ping_db as _ping
    return {"status": "ok", "version": "1.0.0", "mongodb": _ping()}
FRONTEND_DIST = (
    Path(__file__).resolve().parents[2]
    / "frontend"
    / "dist"
)

app.mount(
    "/",
    StaticFiles(directory=str(FRONTEND_DIST), html=True),
    name="frontend"
)