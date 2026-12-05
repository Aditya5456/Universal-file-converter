"""Conversion history routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from backend.app.api.dependencies import get_history_service, get_job_service
from backend.app.services.cleanup_service import safe_rmtree
from backend.app.services.history_service import HistoryService
from backend.app.services.job_service import JobService
from converters.base import ConverterError

router = APIRouter(prefix="/api", tags=["history"])


@router.get("/history")
def list_history(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    q: str = Query(default="", max_length=120),
    status: str = Query(default="", max_length=24),
    history: HistoryService = Depends(get_history_service),
) -> dict:
    return history.list(limit=limit, offset=offset, query=q, status=status)


@router.delete("/history")
def clear_history(
    delete_outputs: bool = Query(default=False),
    history: HistoryService = Depends(get_history_service),
    jobs: JobService = Depends(get_job_service),
) -> dict:
    cleared = history.clear()
    outputs_removed = 0
    if delete_outputs and jobs.jobs_root.exists():
        active = jobs.active_job_ids()
        for child in list(jobs.jobs_root.iterdir()):
            if child.is_dir() and child.name not in active:
                if safe_rmtree(jobs.jobs_root, child):
                    outputs_removed += 1
    return {"cleared": cleared, "outputs_removed": outputs_removed}


@router.delete("/history/{entry_id}")
def delete_history_entry(
    entry_id: str,
    jobs: JobService = Depends(get_job_service),
) -> dict:
    removed = jobs.delete_history_entry_and_output(entry_id)
    if not removed:
        raise ConverterError("NOT_FOUND", "History entry not found.")
    return {"deleted": True, "id": entry_id}
