"""Job creation, status, cancellation, retry, and safe downloads."""

from __future__ import annotations

import json
import mimetypes

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse
from pydantic import ValidationError

from backend.app.api.dependencies import get_job_service
from backend.app.schemas import JobMetadataPayload
from backend.app.services.job_service import JobService
from converters.base import ConverterError

router = APIRouter(prefix="/api", tags=["jobs"])

PREVIEW_MEDIA_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".bmp": "image/bmp",
    ".ico": "image/x-icon",
    ".pdf": "application/pdf",
}


@router.post("/jobs", status_code=201)
async def create_job(
    files: list[UploadFile] = File(...),
    metadata: str = Form(...),
    service: JobService = Depends(get_job_service),
) -> dict:
    try:
        raw = json.loads(metadata)
        parsed = JobMetadataPayload.model_validate(raw)
    except (json.JSONDecodeError, ValidationError) as exc:
        raise ConverterError("VALIDATION", "Invalid job metadata payload.") from exc
    targets = [target.model_dump() for target in parsed.targets]
    return await service.create_job(files, targets)


@router.get("/jobs")
def list_jobs(service: JobService = Depends(get_job_service)) -> dict:
    return {"jobs": service.list_jobs()}


@router.get("/jobs/{job_id}")
def get_job(job_id: str, service: JobService = Depends(get_job_service)) -> dict:
    job = service.get_job(job_id)
    if job is None:
        raise ConverterError("NOT_FOUND", "Job not found.")
    return job


@router.post("/jobs/{job_id}/cancel")
def cancel_job(job_id: str, service: JobService = Depends(get_job_service)) -> dict:
    job = service.cancel_job(job_id)
    if job is None:
        raise ConverterError("NOT_FOUND", "Job not found.")
    return job


@router.post("/jobs/{job_id}/retry")
def retry_job(job_id: str, service: JobService = Depends(get_job_service)) -> dict:
    job = service.retry_job(job_id)
    if job is None:
        raise ConverterError("NOT_FOUND", "Job not found.")
    return job


@router.get("/jobs/{job_id}/items/{item_id}/download")
def download_item(
    job_id: str,
    item_id: str,
    service: JobService = Depends(get_job_service),
) -> FileResponse:
    path, filename = service.resolve_download(job_id, item_id)
    media_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    return FileResponse(
        path=path,
        media_type=media_type,
        filename=filename,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/jobs/{job_id}/download-all")
def download_all(
    job_id: str,
    service: JobService = Depends(get_job_service),
) -> FileResponse:
    zip_path, filename = service.build_download_all_zip(job_id)
    return FileResponse(
        path=zip_path,
        media_type="application/zip",
        filename=filename,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/jobs/{job_id}/items/{item_id}/preview")
def preview_item(
    job_id: str,
    item_id: str,
    service: JobService = Depends(get_job_service),
) -> FileResponse:
    path, filename = service.resolve_download(job_id, item_id)
    suffix = path.suffix.lower()
    media_type = PREVIEW_MEDIA_TYPES.get(suffix)
    if media_type is None:
        raise ConverterError("UNSUPPORTED_PREVIEW", "Preview is available only for image and PDF outputs.")
    return FileResponse(
        path=path,
        media_type=media_type,
        headers={
            "Content-Disposition": f'inline; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; sandbox",
        },
    )
