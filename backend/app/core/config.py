"""
Application configuration.

All values are read from environment variables (or the .env file in the
backend directory).  Defaults are suitable for local development.
"""

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
from typing import Literal


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── MongoDB ───────────────────────────────────────────────────────────────
    mongodb_uri: str = Field("mongodb://localhost:27017", alias="MONGODB_URI")
    mongodb_db_name: str = Field("video_tracking", alias="MONGODB_DB_NAME")
    mongodb_server_selection_timeout_ms: int = Field(
        5000, alias="MONGODB_SERVER_SELECTION_TIMEOUT_MS"
    )

    # ── Storage ───────────────────────────────────────────────────────────────
    storage_root: Path = Field(
        Path(__file__).resolve().parents[3] / "storage",
        alias="STORAGE_ROOT",
    )
    videos_dir: Path = Field(
        Path(__file__).resolve().parents[3] / "storage" / "videos",
        alias="VIDEOS_DIR",
    )
    frames_dir: Path = Field(
        Path(__file__).resolve().parents[3] / "storage" / "extracted_frames",
        alias="FRAMES_DIR",
    )
    annotated_dir: Path = Field(
        Path(__file__).resolve().parents[3] / "storage" / "annotated_frames",
        alias="ANNOTATED_DIR",
    )

    # ── Frame extraction ──────────────────────────────────────────────────────
    frame_extraction_mode: Literal["every_frame", "every_second", "every_n_frames"] = Field(
        "every_second", alias="FRAME_EXTRACTION_MODE"
    )
    frame_extraction_n: int = Field(5, alias="FRAME_EXTRACTION_N")

    # ── API ───────────────────────────────────────────────────────────────────
    api_host: str = Field("0.0.0.0", alias="API_HOST")
    api_port: int = Field(8000, alias="API_PORT")
    cors_origins: str = Field("", alias="CORS_ORIGINS")

    # Allowed video MIME types / extensions
    allowed_video_extensions: tuple[str, ...] = (".mp4", ".avi", ".mov", ".mkv")
    max_video_size_mb: int = 2048  # 2 GB hard ceiling

    def ensure_storage_dirs(self) -> None:
        """Create storage directories if they do not exist."""
        for d in (self.videos_dir, self.frames_dir, self.annotated_dir):
            d.mkdir(parents=True, exist_ok=True)


settings = Settings()
backend_dir = Path(__file__).resolve().parents[2]
for field_name in ("storage_root", "videos_dir", "frames_dir", "annotated_dir"):
    path = getattr(settings, field_name)
    if not path.is_absolute():
        setattr(settings, field_name, (backend_dir / path).resolve())
settings.ensure_storage_dirs()
