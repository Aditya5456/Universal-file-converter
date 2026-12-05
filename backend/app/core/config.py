"""Typed settings. The default host is loopback and cannot be widened."""

from __future__ import annotations

from pathlib import Path

import platformdirs
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="UFC_", env_file=".env", extra="ignore")

    app_name: str = "Universal File Converter"
    version: str = "1.0.0"
    host: str = "127.0.0.1"
    port: int = 8765
    data_dir: Path | None = None
    cors_origins: str = "http://127.0.0.1:5173,http://localhost:5173,http://127.0.0.1:8765,http://localhost:8765"
    max_file_bytes: int = 100 * 1024 * 1024
    max_files: int = 20
    max_batch_bytes: int = 200 * 1024 * 1024
    max_concurrent: int = 2
    process_timeout_sec: int = 180
    output_retention_hours: int = 24
    cleanup_interval_sec: int = 600
    max_image_pixels: int = 40_000_000
    max_pdf_pages: int = 50
    max_pdf_dpi: int = 200
    max_archive_entries: int = 200
    max_archive_bytes: int = 200 * 1024 * 1024
    max_archive_ratio: float = 100.0
    ffmpeg_path: str = ""
    ffprobe_path: str = ""
    libreoffice_path: str = ""
    pandoc_path: str = ""
    seven_zip_path: str = ""
    allow_testserver: bool = False
    open_browser: bool = False

    @field_validator("host")
    @classmethod
    def loopback_only(cls, value: str) -> str:
        if value not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("Refusing a non-loopback host. This application binds to 127.0.0.1 by default.")
        return value

    @field_validator("max_concurrent")
    @classmethod
    def concurrent_bounds(cls, value: int) -> int:
        if value < 1 or value > 4:
            raise ValueError("Concurrency must stay between 1 and 4.")
        return value

    def resolved_data_dir(self) -> Path:
        if self.data_dir is not None:
            return Path(self.data_dir)
        return Path(platformdirs.user_data_dir("UniversalFileConverter", appauthor=False))

    def origin_list(self) -> list[str]:
        configured = [item.strip() for item in self.cors_origins.split(",") if item.strip()]
        runtime_origins = [
            f"http://127.0.0.1:{self.port}",
            f"http://localhost:{self.port}",
            f"http://[::1]:{self.port}",
        ]
        return list(dict.fromkeys([*configured, *runtime_origins]))

    def limits(self) -> dict:
        return {
            "max_image_pixels": self.max_image_pixels,
            "max_pdf_pages": self.max_pdf_pages,
            "max_pdf_dpi": self.max_pdf_dpi,
            "max_archive_entries": self.max_archive_entries,
            "max_archive_bytes": self.max_archive_bytes,
            "max_archive_ratio": self.max_archive_ratio,
            "max_file_bytes": self.max_file_bytes,
        }


def get_settings() -> Settings:
    return Settings()
