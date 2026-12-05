"""App-owned temporary and expired output cleanup."""

from __future__ import annotations

import shutil
import time
from pathlib import Path

from backend.app.core.security import resolve_under
from converters.base import UnsafePath


def safe_rmtree(root: Path, target: Path) -> bool:
    """Delete target only if it resolves strictly beneath root."""
    try:
        resolved = resolve_under(root, target)
    except UnsafePath:
        return False
    if not resolved.exists():
        return False
    if resolved.is_symlink():
        resolved.unlink(missing_ok=True)
        return True
    shutil.rmtree(resolved, ignore_errors=True)
    return True


def cleanup_expired_jobs(jobs_root: Path, retention_hours: int, history_service=None, active_job_ids: set[str] | None = None) -> int:
    """Remove expired job directories under jobs_root."""
    if not jobs_root.exists():
        return 0
    cutoff = time.time() - max(1, retention_hours) * 3600
    removed = 0
    active = active_job_ids or set()
    for child in list(jobs_root.iterdir()):
        if not child.is_dir() or child.name in active:
            continue
        try:
            mtime = child.stat().st_mtime
        except OSError:
            continue
        if mtime < cutoff:
            if safe_rmtree(jobs_root, child):
                removed += 1
                if history_service is not None:
                    history_service.mark_output_expired(child.name)
    return removed


def cleanup_stale_work_dirs(jobs_root: Path) -> int:
    """Remove leftover scratch/input folders on startup so interrupted jobs leave no stale temps."""
    if not jobs_root.exists():
        return 0
    cleaned = 0
    for job_dir in list(jobs_root.iterdir()):
        if not job_dir.is_dir():
            continue
        for sub_name in ("work",):
            sub = job_dir / sub_name
            if sub.exists() and safe_rmtree(jobs_root, sub):
                cleaned += 1
    return cleaned
