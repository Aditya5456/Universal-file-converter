"""Health and runtime capability routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request

from backend.app.api.dependencies import get_app_settings, get_capability_service
from backend.app.core.config import Settings
from backend.app.services.capability_service import CapabilityService

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health(request: Request, settings: Settings = Depends(get_app_settings)) -> dict:
    return {
        "status": "ok",
        "ready": True,
        "app_name": settings.app_name,
        "version": settings.version,
        "csrf_token": request.app.state.csrf_token,
        "limits": {
            "max_file_bytes": settings.max_file_bytes,
            "max_files": settings.max_files,
            "max_batch_bytes": settings.max_batch_bytes,
            "max_concurrent": settings.max_concurrent,
            "process_timeout_sec": settings.process_timeout_sec,
            "max_image_pixels": settings.max_image_pixels,
            "max_pdf_pages": settings.max_pdf_pages,
            "max_pdf_dpi": settings.max_pdf_dpi,
        },
    }


@router.get("/capabilities")
def capabilities(
    refresh: bool = Query(default=False),
    service: CapabilityService = Depends(get_capability_service),
) -> dict:
    snapshot = service.get(refresh=refresh)
    return {
        "tools": snapshot.get("tools", {}),
        "encoders_count": len(snapshot.get("encoders", [])),
        "decoders_count": len(snapshot.get("decoders", [])),
        "warnings": snapshot.get("warnings", []),
        "checked_at": snapshot.get("checked_at", 0),
    }
