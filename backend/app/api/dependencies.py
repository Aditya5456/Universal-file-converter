"""Shared FastAPI dependencies bound to application state."""

from __future__ import annotations

from fastapi import Request

from backend.app.core.config import Settings
from backend.app.services.capability_service import CapabilityService
from backend.app.services.history_service import HistoryService
from backend.app.services.job_service import JobService
from backend.app.services.settings_service import SettingsService


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_capability_service(request: Request) -> CapabilityService:
    return request.app.state.capabilities


def get_history_service(request: Request) -> HistoryService:
    return request.app.state.history


def get_settings_service(request: Request) -> SettingsService:
    return request.app.state.user_settings


def get_job_service(request: Request) -> JobService:
    return request.app.state.jobs
