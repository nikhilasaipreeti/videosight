
"""
FastAPI entry point for VideoSight.
Only explicitly uploaded videos appear in the system.
Pipeline results are stored in MongoDB.
"""

from pathlib import Path
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.core.database import close_client, ping_db

from app.api.routes.videos import router as videos_router
from app.api.routes.detections import router as detections_router
from app.api.routes.tracking import router as tracking_router
from app.api.routes.events import router as events_router
from app.api.routes.faces import router as faces_router


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(name)s - %(message)s",
)

logger = logging.getLogger(__name__)

# Create storage directories BEFORE mounting StaticFiles
settings.ensure_storage_dirs()

FRONTEND_DIST = (
    Path(__file__).resolve().parents[2]
    / "frontend"
    / "dist"
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("=== VideoSight API starting ===")

    try:
        db_status = ping_db()
        logger.info("MongoDB status: %s", db_status)
    except Exception:
        logger.exception("MongoDB connection failed")

    yield

    close_client()
    logger.info("=== VideoSight API stopped ===")


app = FastAPI(
    title="AI Video Person Detection & Tracking",
    description=(
        "Upload video -> Process -> Detect -> Track "
        "-> Face Recognition -> Events -> Analytics"
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# Local development origins.
# Same-origin frontend hosted by Render does not require CORS.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ] + [origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API routers
app.include_router(videos_router)
app.include_router(detections_router)
app.include_router(tracking_router)
app.include_router(events_router)
app.include_router(faces_router)


# Static folders
app.mount(
    "/frames",
    StaticFiles(directory=str(settings.frames_dir)),
    name="frames",
)

app.mount(
    "/annotated",
    StaticFiles(directory=str(settings.annotated_dir)),
    name="annotated",
)


@app.get("/health", tags=["System"])
def health():
    mongodb_available = ping_db()
    return {
        "status": "ok" if mongodb_available else "degraded",
        "version": "1.0.0",
        "mongodb": mongodb_available,
    }


# Serve React frontend LAST
if FRONTEND_DIST.exists():
    app.mount(
        "/",
        StaticFiles(directory=str(FRONTEND_DIST), html=True),
        name="frontend",
    )
else:
    logger.warning(
        "Frontend build not found at %s", FRONTEND_DIST
    )
