"""Local application settings routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from backend.app.api.dependencies import get_settings_service
from backend.app.schemas import SettingsUpdate
from backend.app.services.settings_service import SettingsService

router = APIRouter(prefix="/api", tags=["settings"])


@router.get("/settings")
def get_settings_route(service: SettingsService = Depends(get_settings_service)) -> dict:
    return service.get()


@router.put("/settings")
def update_settings_route(
    payload: SettingsUpdate,
    service: SettingsService = Depends(get_settings_service),
) -> dict:
    return service.update(payload.model_dump(exclude_none=True))
