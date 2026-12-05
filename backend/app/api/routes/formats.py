"""Registry-driven format catalog and upload inspection endpoints."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, File, UploadFile

from backend.app.api.dependencies import get_app_settings, get_capability_service
from backend.app.core.config import Settings
from backend.app.core.security import SecurityError, safe_display_name
from backend.app.services.capability_service import CapabilityService
from backend.app.services.detection_service import detect_file_type
from converters.base import ConverterError
from converters.registry import CATEGORY_LABELS, CATEGORY_ORDER, enabled_routes, public_route_catalog, unavailable_routes

router = APIRouter(prefix="/api", tags=["formats"])


@router.get("/formats")
def list_formats(service: CapabilityService = Depends(get_capability_service)) -> dict:
    snapshot = service.get()
    return public_route_catalog(snapshot)


@router.get("/formats/{category}")
def list_category_formats(category: str, service: CapabilityService = Depends(get_capability_service)) -> dict:
    if category not in CATEGORY_ORDER:
        raise ConverterError("NOT_FOUND", "Unknown format category.")
    snapshot = service.get()
    catalog = public_route_catalog(snapshot, category=category)
    return {
        "category": category,
        "label": CATEGORY_LABELS.get(category, category.title()),
        "routes": catalog["routes"],
    }


@router.post("/inspect")
async def inspect_files(
    files: list[UploadFile] = File(...),
    settings: Settings = Depends(get_app_settings),
    capabilities: CapabilityService = Depends(get_capability_service),
) -> dict:
    if not files:
        raise ConverterError("VALIDATION", "Select at least one file to inspect.")
    if len(files) > settings.max_files:
        raise ConverterError("VALIDATION", f"At most {settings.max_files} files can be selected at once.")

    snapshot = capabilities.get()
    results = []
    temp_root = Path(tempfile.mkdtemp(prefix="ufc-inspect-"))
    try:
        for index, upload in enumerate(files):
            display_name = safe_display_name(upload.filename)
            temp_file = temp_root / f"item-{index}.bin"
            size = 0
            too_large = False
            with temp_file.open("wb") as handle:
                while True:
                    chunk = await upload.read(64 * 1024)
                    if not chunk:
                        break
                    size += len(chunk)
                    if size > settings.max_file_bytes:
                        too_large = True
                        break
                    handle.write(chunk)
            if too_large:
                results.append(
                    {
                        "file_index": index,
                        "display_name": display_name,
                        "size_bytes": size,
                        "supported": False,
                        "detected_format": None,
                        "detail": "",
                        "error": f"File exceeds the {settings.max_file_bytes // (1024 * 1024)} MB limit.",
                        "routes": [],
                        "unavailable_routes": [],
                    }
                )
                continue
            try:
                detected = detect_file_type(temp_file, display_name)
                compat = [route.to_public() for route in enabled_routes(snapshot, input_format=detected.format)]
                blocked = unavailable_routes(snapshot, input_format=detected.format)
                results.append(
                    {
                        "file_index": index,
                        "display_name": display_name,
                        "size_bytes": size,
                        "supported": len(compat) > 0,
                        "detected_format": detected.format,
                        "confidence": detected.confidence,
                        "detail": detected.detail,
                        "error": "" if compat else "No conversion routes are enabled for this file type on this machine.",
                        "routes": compat,
                        "unavailable_routes": blocked,
                    }
                )
            except SecurityError as exc:
                results.append(
                    {
                        "file_index": index,
                        "display_name": display_name,
                        "size_bytes": size,
                        "supported": False,
                        "detected_format": None,
                        "detail": "",
                        "error": exc.message,
                        "routes": [],
                        "unavailable_routes": [],
                    }
                )
    finally:
        shutil.rmtree(temp_root, ignore_errors=True)
    return {"files": results}
