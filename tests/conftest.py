"""Shared pytest fixtures for isolated FastAPI and converter testing."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.main import create_app


@pytest.fixture()
def app_settings(tmp_path: Path) -> Settings:
    return Settings(
        data_dir=tmp_path / "app-data",
        allow_testserver=True,
        max_file_bytes=2 * 1024 * 1024,
        max_batch_bytes=4 * 1024 * 1024,
        max_files=10,
        cleanup_interval_sec=3600,
    )


@pytest.fixture()
def client(app_settings: Settings) -> tuple[TestClient, dict[str, str]]:
    app = create_app(app_settings)
    with TestClient(app) as test_client:
        health = test_client.get("/api/health").json()
        headers = {"X-UFC-CSRF": health["csrf_token"]}
        yield test_client, headers
