"""FastAPI application entrypoint with loopback, Origin, CSRF, and cleanup controls."""

from __future__ import annotations

import asyncio
import contextlib
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.app.api.routes import formats, health, history, jobs, settings as settings_routes, ws
from backend.app.core.config import Settings, get_settings
from backend.app.core.logging import configure_logging
from backend.app.core.security import SecurityError, hostname_from_header
from backend.app.services.capability_service import CapabilityService
from backend.app.services.cleanup_service import cleanup_expired_jobs, cleanup_stale_work_dirs
from backend.app.services.history_service import HistoryService
from backend.app.services.job_service import JobService
from backend.app.services.settings_service import SettingsService
from converters.base import ConverterError


def _error_response(status_code: int, code: str, message: str, details: str = "", retryable: bool = False) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "error": {
                "code": code,
                "message": message,
                "details": details,
                "retryable": retryable,
            }
        },
    )


def _status_for_code(code: str) -> int:
    mapping = {
        "NOT_FOUND": 404,
        "FILE_TOO_LARGE": 413,
        "BATCH_TOO_LARGE": 413,
        "DEPENDENCY_MISSING": 503,
        "FORBIDDEN": 403,
        "CSRF_INVALID": 403,
        "TIMEOUT": 504,
    }
    if code in {"VALIDATION", "UNSUPPORTED_CONVERSION", "UNSUPPORTED_FILE", "EMPTY_FILE", "TYPE_MISMATCH", "ENCRYPTED_PDF", "LIMIT_EXCEEDED", "ARCHIVE_LIMIT", "ARCHIVE_UNSAFE", "UNSUPPORTED_PREVIEW"}:
        return 400
    return mapping.get(code, 500)


def create_app(custom_settings: Settings | None = None) -> FastAPI:
    app_settings = custom_settings or get_settings()
    data_dir = app_settings.resolved_data_dir()
    data_dir.mkdir(parents=True, exist_ok=True)
    logger = configure_logging(data_dir / "logs" / "app.log")

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        cleanup_stale_work_dirs(application.state.jobs.jobs_root)
        retention = application.state.user_settings.get().get("output_retention_hours", app_settings.output_retention_hours)
        cleanup_expired_jobs(application.state.jobs.jobs_root, retention, application.state.history, set())

        async def _periodic_cleanup() -> None:
            while True:
                await asyncio.sleep(app_settings.cleanup_interval_sec)
                hours = application.state.user_settings.get().get("output_retention_hours", app_settings.output_retention_hours)
                cleanup_expired_jobs(
                    application.state.jobs.jobs_root,
                    hours,
                    application.state.history,
                    application.state.jobs.active_job_ids(),
                )

        task = asyncio.create_task(_periodic_cleanup())
        logger.info("startup complete version=%s", app_settings.version)
        try:
            yield
        finally:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
            application.state.jobs.shutdown()

    app = FastAPI(title=app_settings.app_name, version=app_settings.version, lifespan=lifespan)

    capabilities = CapabilityService(app_settings)
    history_service = HistoryService(data_dir / "database" / "history.sqlite3")
    user_settings = SettingsService(app_settings)
    job_service = JobService(app_settings, capabilities, history_service)

    app.state.settings = app_settings
    app.state.capabilities = capabilities
    app.state.history = history_service
    app.state.user_settings = user_settings
    app.state.jobs = job_service
    app.state.csrf_token = secrets.token_urlsafe(32)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.origin_list(),
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-UFC-CSRF"],
    )

    @app.middleware("http")
    async def local_security_guard(request: Request, call_next):
        host = hostname_from_header(request.headers.get("host", ""))
        allowed_hosts = {"127.0.0.1", "localhost", "::1"}
        if app_settings.allow_testserver:
            allowed_hosts.add("testserver")
        if host not in allowed_hosts:
            return _error_response(403, "FORBIDDEN", "Non-local host headers are rejected.")

        origin = request.headers.get("origin")
        if origin and origin not in app_settings.origin_list():
            return _error_response(403, "FORBIDDEN", "Requests from this origin are not allowed.")

        if request.method in {"POST", "PUT", "PATCH", "DELETE"} and request.url.path.startswith("/api/"):
            token = request.headers.get("x-ufc-csrf", "")
            if not token or not secrets.compare_digest(token, request.app.state.csrf_token):
                return _error_response(403, "CSRF_INVALID", "Missing or invalid local session token.")

        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        return response

    @app.exception_handler(ConverterError)
    async def handle_converter_error(_request: Request, exc: ConverterError):
        return _error_response(_status_for_code(exc.code), exc.code, exc.message, exc.details, exc.retryable)

    @app.exception_handler(SecurityError)
    async def handle_security_error(_request: Request, exc: SecurityError):
        return _error_response(_status_for_code(exc.code), exc.code, exc.message, exc.details, False)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_request: Request, _exc: RequestValidationError):
        return _error_response(400, "VALIDATION", "The request parameters are invalid.")

    @app.exception_handler(HTTPException)
    async def handle_http_error(_request: Request, exc: HTTPException):
        return _error_response(exc.status_code, "HTTP_ERROR", str(exc.detail))

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, _exc: Exception):
        logger.exception("unhandled server error")
        return _error_response(500, "INTERNAL_ERROR", "An unexpected local server error occurred.")

    app.include_router(health.router)
    app.include_router(formats.router)
    app.include_router(jobs.router)
    app.include_router(history.router)
    app.include_router(settings_routes.router)
    app.include_router(ws.router)

    dist_dir = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if dist_dir.exists():
        assets_dir = dist_dir / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

        @app.get("/{full_path:path}")
        def serve_spa(full_path: str):
            if full_path.startswith("api/"):
                return _error_response(404, "NOT_FOUND", "Endpoint not found.")
            candidate = (dist_dir / full_path).resolve()
            if full_path and candidate.is_file() and candidate.is_relative_to(dist_dir.resolve()):
                return FileResponse(candidate)
            return FileResponse(dist_dir / "index.html")

    return app


app = create_app()
