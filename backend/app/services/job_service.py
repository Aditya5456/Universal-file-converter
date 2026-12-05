"""Background job execution, state transitions, downloads, and WebSocket notifications."""

from __future__ import annotations

import asyncio
import logging
import shutil
import threading
import time
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from fastapi import UploadFile

from backend.app.core.config import Settings
from backend.app.core.security import SecurityError, resolve_under, safe_display_name, safe_stem
from backend.app.services.capability_service import CapabilityService
from backend.app.services.cleanup_service import safe_rmtree
from backend.app.services.detection_service import detect_file_type
from backend.app.services.history_service import HistoryService
from converters.base import CancelledError, ConvertContext, ConverterError, apply_options
from converters.proc import ProcessRegistry
from converters.registry import find_route

logger = logging.getLogger("ufc")


@dataclass
class JobItemState:
    item_id: str
    file_index: int
    display_name: str
    output_stem: str
    input_bytes: int
    input_format: str
    output_format: str
    options: dict[str, Any]
    status: str = "queued"
    stage: str = "Queued"
    progress: float | None = None
    warning: str = ""
    error: dict[str, Any] | None = None
    output_path: Path | None = None
    output_filename: str = ""
    output_bytes: int = 0
    duration_ms: int = 0
    input_path: Path | None = None
    work_dir: Path | None = None
    cancel_event: threading.Event = field(default_factory=threading.Event)

    def to_public(self, job_id: str) -> dict[str, Any]:
        download_ready = self.status == "completed" and self.output_path is not None and self.output_path.exists()
        preview_ready = download_ready and self.output_filename.lower().endswith(
            (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".ico", ".pdf")
        )
        return {
            "item_id": self.item_id,
            "job_id": job_id,
            "file_index": self.file_index,
            "display_name": self.display_name,
            "input_format": self.input_format,
            "output_format": self.output_format,
            "status": self.status,
            "stage": self.stage,
            "progress": self.progress,
            "warning": self.warning,
            "error": self.error,
            "input_bytes": self.input_bytes,
            "output_bytes": self.output_bytes,
            "output_filename": self.output_filename,
            "duration_ms": self.duration_ms,
            "download_url": f"/api/jobs/{job_id}/items/{self.item_id}/download" if download_ready else None,
            "preview_url": f"/api/jobs/{job_id}/items/{self.item_id}/preview" if preview_ready else None,
            "can_retry": self.status == "failed" and self.input_path is not None and self.input_path.exists(),
        }


@dataclass
class JobState:
    job_id: str
    created_at: float
    job_dir: Path
    items: list[JobItemState] = field(default_factory=list)

    def summary(self) -> dict[str, int]:
        counts = {"queued": 0, "validating": 0, "processing": 0, "completed": 0, "failed": 0, "cancelled": 0}
        for item in self.items:
            counts[item.status] = counts.get(item.status, 0) + 1
        return counts

    def overall_status(self) -> str:
        statuses = {item.status for item in self.items}
        if not statuses:
            return "completed"
        if statuses & {"processing", "validating"}:
            return "processing"
        if "queued" in statuses:
            return "queued"
        if statuses == {"cancelled"}:
            return "cancelled"
        if statuses == {"completed"}:
            return "completed"
        if "completed" in statuses:
            return "partial"
        return "failed"

    def to_public(self) -> dict[str, Any]:
        counts = self.summary()
        return {
            "job_id": self.job_id,
            "status": self.overall_status(),
            "created_at": self.created_at,
            "counts": counts,
            "has_downloads": any(
                item.status == "completed" and item.output_path is not None and item.output_path.exists()
                for item in self.items
            ),
            "items": [item.to_public(self.job_id) for item in self.items],
        }


class JobService:
    def __init__(
        self,
        settings: Settings,
        capabilities: CapabilityService,
        history: HistoryService,
    ) -> None:
        self._settings = settings
        self._capabilities = capabilities
        self._history = history
        self._jobs_root = settings.resolved_data_dir() / "jobs"
        self._jobs_root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._jobs: dict[str, JobState] = {}
        self._processes = ProcessRegistry()
        self._executor = ThreadPoolExecutor(max_workers=settings.max_concurrent, thread_name_prefix="ufc-worker")
        self._subscribers: dict[str, list[tuple[asyncio.AbstractEventLoop, asyncio.Queue]]] = {}

    @property
    def jobs_root(self) -> Path:
        return self._jobs_root

    def active_job_ids(self) -> set[str]:
        with self._lock:
            return {
                job_id
                for job_id, job in self._jobs.items()
                if job.overall_status() in {"queued", "processing"}
            }

    def shutdown(self) -> None:
        with self._lock:
            jobs = list(self._jobs.values())
        for job in jobs:
            for item in job.items:
                if item.status in {"queued", "validating", "processing"}:
                    item.cancel_event.set()
                    self._processes.kill(item.item_id)
        self._executor.shutdown(wait=False, cancel_futures=True)

    def subscribe(self, job_id: str, loop: asyncio.AbstractEventLoop) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue(maxsize=64)
        with self._lock:
            self._subscribers.setdefault(job_id, []).append((loop, queue))
        return queue

    def unsubscribe(self, job_id: str, queue: asyncio.Queue) -> None:
        with self._lock:
            subs = self._subscribers.get(job_id, [])
            self._subscribers[job_id] = [(lp, q) for lp, q in subs if q is not queue]

    def _notify(self, job: JobState) -> None:
        payload = job.to_public()
        with self._lock:
            subs = list(self._subscribers.get(job.job_id, []))
        for loop, queue in subs:
            if loop.is_closed():
                continue
            try:
                loop.call_soon_threadsafe(_enqueue_latest, queue, payload)
            except RuntimeError:
                pass

    async def _save_upload_limited(self, upload: UploadFile, dest: Path, max_bytes: int, batch_remaining: list[int]) -> int:
        written = 0
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("wb") as handle:
            while True:
                chunk = await upload.read(64 * 1024)
                if not chunk:
                    break
                written += len(chunk)
                if written > max_bytes:
                    raise ConverterError("FILE_TOO_LARGE", f"File exceeds the {max_bytes // (1024 * 1024)} MB limit.")
                batch_remaining[0] -= len(chunk)
                if batch_remaining[0] < 0:
                    raise ConverterError("BATCH_TOO_LARGE", "Total batch size exceeds the configured limit.")
                handle.write(chunk)
        return written

    async def create_job(self, files: list[UploadFile], targets: list[dict[str, Any]]) -> dict[str, Any]:
        if not files:
            raise ConverterError("VALIDATION", "Select at least one file to convert.")
        if len(files) > self._settings.max_files:
            raise ConverterError("VALIDATION", f"At most {self._settings.max_files} files can be uploaded per batch.")
        if len(targets) != len(files):
            raise ConverterError("VALIDATION", "Target metadata count does not match the uploaded files.")

        by_index: dict[int, dict[str, Any]] = {}
        for entry in targets:
            idx = int(entry["file_index"])
            if idx < 0 or idx >= len(files) or idx in by_index:
                raise ConverterError("VALIDATION", "Invalid file target mapping.")
            by_index[idx] = entry

        job_id = uuid.uuid4().hex
        job_dir = resolve_under(self._jobs_root, self._jobs_root / job_id)
        input_dir = job_dir / "input"
        output_dir = job_dir / "output"
        input_dir.mkdir(parents=True, exist_ok=True)
        output_dir.mkdir(parents=True, exist_ok=True)

        job = JobState(job_id=job_id, created_at=time.time(), job_dir=job_dir)
        batch_remaining = [self._settings.max_batch_bytes]
        snapshot = self._capabilities.get()

        try:
            for index, upload in enumerate(files):
                target_spec = by_index[index]
                item_id = uuid.uuid4().hex[:16]
                display_name = safe_display_name(upload.filename)
                stem = safe_stem(display_name)
                raw_target = str(target_spec["output_format"]).strip().lower()
                raw_options = target_spec.get("options") or {}
                stored_input = resolve_under(input_dir, input_dir / f"{item_id}.upload")

                size_bytes = await self._save_upload_limited(
                    upload,
                    stored_input,
                    self._settings.max_file_bytes,
                    batch_remaining,
                )

                item = JobItemState(
                    item_id=item_id,
                    file_index=index,
                    display_name=display_name,
                    output_stem=stem,
                    input_bytes=size_bytes,
                    input_format="unknown",
                    output_format=raw_target,
                    options=raw_options if isinstance(raw_options, dict) else {},
                    input_path=stored_input,
                )
                try:
                    detected = detect_file_type(stored_input, display_name)
                    item.input_format = detected.format
                    route = find_route(detected.format, raw_target, snapshot)
                    if route is None:
                        unavail = find_route(detected.format, raw_target, None)
                        if unavail is not None:
                            raise ConverterError("DEPENDENCY_MISSING", "A required conversion tool is not installed for this route.")
                        raise ConverterError(
                            "UNSUPPORTED_CONVERSION",
                            f"Cannot convert {detected.format.upper()} to {raw_target.upper()}.",
                        )
                    item.options = apply_options(route, item.options)
                except (SecurityError, ConverterError) as exc:
                    item.status = "failed"
                    item.stage = "Rejected"
                    item.error = {
                        "code": getattr(exc, "code", "VALIDATION"),
                        "message": getattr(exc, "message", str(exc)),
                        "details": getattr(exc, "details", ""),
                        "retryable": False,
                    }
                    stored_input.unlink(missing_ok=True)
                    item.input_path = None
                    self._record_history(job.job_id, item)
                job.items.append(item)
        except Exception:
            safe_rmtree(self._jobs_root, job_dir)
            raise

        with self._lock:
            self._jobs[job_id] = job

        for item in job.items:
            if item.status == "queued":
                self._executor.submit(self._run_item, job, item)

        self._notify(job)
        logger.info("created job=%s items=%d", job_id, len(job.items))
        return job.to_public()

    def _run_item(self, job: JobState, item: JobItemState) -> None:
        started = time.monotonic()
        snapshot = self._capabilities.get()
        output_dir = job.job_dir / "output"
        work_dir = resolve_under(job.job_dir, job.job_dir / "work" / item.item_id)
        work_dir.mkdir(parents=True, exist_ok=True)
        item.work_dir = work_dir

        def report(stage: str, pct: float | None) -> None:
            with self._lock:
                item.stage = stage
                item.progress = round(pct, 1) if pct is not None else None
            self._notify(job)

        try:
            if item.cancel_event.is_set():
                raise CancelledError()
            with self._lock:
                item.status = "validating"
                item.stage = "Validating input"
            self._notify(job)

            if item.input_path is None or not item.input_path.exists():
                raise ConverterError("INPUT_MISSING", "Original input file is no longer available.")

            route = find_route(item.input_format, item.output_format, snapshot)
            if route is None:
                raise ConverterError("UNSUPPORTED_CONVERSION", "This conversion route is not enabled.")
            validated_options = apply_options(route, item.options)

            with self._lock:
                item.status = "processing"
                item.stage = "Starting conversion"
                item.progress = None
            self._notify(job)

            ctx = ConvertContext(
                input_path=item.input_path,
                output_dir=output_dir,
                work_dir=work_dir,
                output_stem=item.output_stem,
                output_format=item.output_format,
                options=validated_options,
                timeout_sec=self._settings.process_timeout_sec,
                limits=self._settings.limits(),
                cancel_event=item.cancel_event,
                report=report,
                item_id=item.item_id,
                capabilities=snapshot,
                processes=self._processes,
            )
            result = route.converter(ctx)
            if item.cancel_event.is_set():
                raise CancelledError()
            if not result.path.exists() or result.path.stat().st_size <= 0:
                raise ConverterError("OUTPUT_INVALID", "Conversion produced an empty file.")

            report("Validating output", None)
            route.validate_output(result.path)

            ext = result.path.suffix.lower().lstrip(".") or item.output_format
            download_name = f"{item.output_stem}.{ext}"
            final_path = resolve_under(output_dir, output_dir / f"{item.item_id}-{download_name}")
            shutil.move(str(result.path), str(final_path))

            elapsed_ms = int((time.monotonic() - started) * 1000)
            with self._lock:
                item.status = "completed"
                item.stage = "Completed"
                item.progress = 100.0
                item.warning = result.warning
                item.output_path = final_path
                item.output_filename = download_name
                item.output_bytes = final_path.stat().st_size
                item.duration_ms = elapsed_ms
                item.error = None
            # Remove uploaded input once completed
            if item.input_path is not None:
                item.input_path.unlink(missing_ok=True)
                item.input_path = None
        except CancelledError:
            elapsed_ms = int((time.monotonic() - started) * 1000)
            with self._lock:
                item.status = "cancelled"
                item.stage = "Cancelled"
                item.progress = None
                item.duration_ms = elapsed_ms
                item.error = {
                    "code": "CANCELLED",
                    "message": "Conversion was cancelled.",
                    "details": "",
                    "retryable": False,
                }
            if item.input_path is not None:
                item.input_path.unlink(missing_ok=True)
                item.input_path = None
        except ConverterError as exc:
            elapsed_ms = int((time.monotonic() - started) * 1000)
            with self._lock:
                item.status = "failed"
                item.stage = "Failed"
                item.progress = None
                item.duration_ms = elapsed_ms
                item.error = {
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                    "retryable": exc.retryable,
                }
        except Exception:
            elapsed_ms = int((time.monotonic() - started) * 1000)
            logger.exception("unexpected conversion error job=%s item=%s", job.job_id, item.item_id)
            with self._lock:
                item.status = "failed"
                item.stage = "Failed"
                item.progress = None
                item.duration_ms = elapsed_ms
                item.error = {
                    "code": "CONVERTER_FAILED",
                    "message": "Conversion failed due to an internal error.",
                    "details": "",
                    "retryable": True,
                }
        finally:
            safe_rmtree(job.job_dir, work_dir)
            item.work_dir = None
            self._record_history(job.job_id, item)
            self._notify(job)
            logger.info("finished job=%s item=%s status=%s", job.job_id, item.item_id, item.status)

    def _record_history(self, job_id: str, item: JobItemState) -> None:
        self._history.record(
            {
                "id": item.item_id,
                "job_id": job_id,
                "item_id": item.item_id,
                "display_name": item.display_name,
                "input_format": item.input_format,
                "output_format": item.output_format,
                "status": item.status,
                "input_bytes": item.input_bytes,
                "output_bytes": item.output_bytes,
                "duration_ms": item.duration_ms,
                "error_summary": (item.error or {}).get("message", ""),
                "warning": item.warning,
                "output_filename": item.output_filename,
                "output_available": item.status == "completed" and item.output_path is not None and item.output_path.exists(),
                "created_at": time.time(),
            }
        )

    def list_jobs(self) -> list[dict[str, Any]]:
        with self._lock:
            jobs = sorted(self._jobs.values(), key=lambda j: j.created_at, reverse=True)
            return [job.to_public() for job in jobs[:50]]

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            job = self._jobs.get(job_id)
            return job.to_public() if job else None

    def cancel_job(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return None
            targets = [item for item in job.items if item.status in {"queued", "validating", "processing"}]
        for item in targets:
            item.cancel_event.set()
            self._processes.kill(item.item_id)
            if item.status == "queued":
                with self._lock:
                    item.status = "cancelled"
                    item.stage = "Cancelled"
                    item.error = {"code": "CANCELLED", "message": "Conversion was cancelled.", "details": "", "retryable": False}
                if item.input_path is not None:
                    item.input_path.unlink(missing_ok=True)
                    item.input_path = None
                self._record_history(job.job_id, item)
        self._notify(job)
        return job.to_public()

    def retry_job(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return None
            retriable = [
                item
                for item in job.items
                if item.status == "failed" and item.input_path is not None and item.input_path.exists()
            ]
        if not retriable:
            raise ConverterError("VALIDATION", "No failed items with retained input files can be retried.")
        for item in retriable:
            with self._lock:
                item.cancel_event.clear()
                item.status = "queued"
                item.stage = "Queued for retry"
                item.progress = None
                item.error = None
            self._executor.submit(self._run_item, job, item)
        self._notify(job)
        return job.to_public()

    def resolve_download(self, job_id: str, item_id: str) -> tuple[Path, str]:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is not None:
                for item in job.items:
                    if item.item_id == item_id and item.status == "completed" and item.output_path is not None:
                        resolved = resolve_under(self._jobs_root, item.output_path)
                        if resolved.exists():
                            return resolved, item.output_filename
        # Fallback for retained outputs after restart via history table
        entry = self._history.get(item_id)
        if entry and entry["job_id"] == job_id and entry["output_available"]:
            output_dir = resolve_under(self._jobs_root, self._jobs_root / job_id / "output")
            candidate = resolve_under(output_dir, output_dir / f"{item_id}-{entry['output_filename']}")
            if candidate.exists():
                return candidate, entry["output_filename"]
        raise ConverterError("NOT_FOUND", "The converted file was not found or has expired.")

    def build_download_all_zip(self, job_id: str) -> tuple[Path, str]:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                raise ConverterError("NOT_FOUND", "Job not found.")
            completed = [
                (item.output_path, item.output_filename)
                for item in job.items
                if item.status == "completed" and item.output_path is not None and item.output_path.exists()
            ]
        if not completed:
            raise ConverterError("NOT_FOUND", "No completed outputs are available to download.")
        zip_path = resolve_under(job.job_dir, job.job_dir / "completed-files.zip")
        used_names: dict[str, int] = {}
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for file_path, raw_name in completed:
                resolved = resolve_under(self._jobs_root, file_path)
                arcname = _dedup_name(raw_name, used_names)
                archive.write(resolved, arcname=arcname)
        return zip_path, f"converted-{job_id[:8]}.zip"

    def delete_history_entry_and_output(self, entry_id: str) -> bool:
        entry = self._history.delete_one(entry_id)
        if not entry:
            return False
        job_id = entry["job_id"]
        filename = entry.get("output_filename") or ""
        if filename:
            try:
                output_dir = resolve_under(self._jobs_root, self._jobs_root / job_id / "output")
                candidate = resolve_under(output_dir, output_dir / f"{entry_id}-{filename}")
                if candidate.exists():
                    candidate.unlink(missing_ok=True)
            except Exception:
                pass
        return True


def _dedup_name(filename: str, used: dict[str, int]) -> str:
    key = filename.lower()
    count = used.get(key, 0) + 1
    used[key] = count
    if count == 1:
        return filename
    path = Path(filename)
    return f"{path.stem} ({count}){path.suffix}"


def _enqueue_latest(queue: asyncio.Queue, payload: dict[str, Any]) -> None:
    if queue.full():
        try:
            queue.get_nowait()
        except asyncio.QueueEmpty:
            pass
    try:
        queue.put_nowait(payload)
    except asyncio.QueueFull:
        pass
