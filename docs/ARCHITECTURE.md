# Architecture

## System Overview

Universal File Converter separates conversion adapters (`converters/`), web orchestration (`backend/app/`), and the user interface (`frontend/`).

```text
Browser (React + Vite on 127.0.0.1:5173 or FastAPI static dist on 127.0.0.1:8765)
   │  REST + X-UFC-CSRF + WebSocket (/api/ws/jobs/{job_id})
   ▼
FastAPI Backend (127.0.0.1:8765)
   ├── Middleware: Loopback Host check, Origin check, CSRF check, nosniff/no-referrer headers
   ├── Services: CapabilityService, DetectionService, JobService, HistoryService, CleanupService, SettingsService
   └── Bounded ThreadPoolExecutor (max_concurrent = 2 default)
          │
          ▼
Converters + Central Registry (converters/registry.py)
   ├── Pure Python / Native Wheels: Pillow, PyMuPDF, OpenPyXL, Pandas, python-docx, Markdown, py7zr, stdlib
   └── Optional External CLIs (subprocess shell=False): FFmpeg/ffprobe, LibreOffice, Pandoc
```

The frontend keeps orchestration in `frontend/src/App.jsx` and separates presentation by responsibility:

- `components/layout/AppHeader.jsx` renders navigation and live backend readiness.
- `components/conversion/ConvertWorkspace.jsx` composes upload, staged files, job results, and the responsive workspace layout.
- `components/conversion/QuickSettingsPanel.jsx` provides persistent quality and PDF DPI defaults. Defaults are applied only when the selected conversion route supports that option; each file can still override them.
- `utils/conversionOptions.js` validates saved quick defaults and maps them onto route schemas.

## API Endpoints

- `GET /api/health` — Readiness, app version, active limits, and per-launch CSRF token.
- `GET /api/capabilities?refresh=false` — Detected Python packages, CLI executables, encoder/decoder counts, and missing-tool warnings.
- `GET /api/formats` and `GET /api/formats/{category}` — Enabled conversion routes grouped by category from `converters/registry.py`.
- `POST /api/inspect` — Temporary multipart upload inspection returning content-detected format, enabled compatible routes, and disabled routes with reasons.
- `POST /api/jobs` — Multipart file upload + JSON `metadata` (`targets`) creating a batch job and queueing valid items on the thread pool.
- `GET /api/jobs` and `GET /api/jobs/{job_id}` — Job status, per-item stages/progress, errors, and download/preview URLs.
- `WS /api/ws/jobs/{job_id}` — Live job state snapshots pushed from worker updates.
- `POST /api/jobs/{job_id}/cancel` and `POST /api/jobs/{job_id}/retry` — Safe cancellation (process tree kill + work cleanup) and retry for failed items with retained input.
- `GET /api/jobs/{job_id}/items/{item_id}/download` — Single output file download (`Content-Disposition: attachment`).
- `GET /api/jobs/{job_id}/download-all` — ZIP bundle of completed items in a job.
- `GET /api/jobs/{job_id}/items/{item_id}/preview` — Sandboxed inline preview for safe image and PDF outputs.
- `GET /api/history`, `DELETE /api/history`, `DELETE /api/history/{entry_id}` — Metadata-only SQLite history queries and deletion.
- `GET /api/settings`, `PUT /api/settings` — Theme and output retention preferences stored in `settings.json`.

## Runtime Storage Layout

Stored under `%LOCALAPPDATA%\UniversalFileConverter` (or `UFC_DATA_DIR`):

- `database/history.sqlite3` — Metadata only (never file contents).
- `jobs/<job-id>/input/` — Temporary upload (deleted immediately on completion or cancellation; retained until expiry only for failed items to support Retry).
- `jobs/<job-id>/work/` — Per-item scratch folder (always deleted in `finally`, plus purged on startup if stale).
- `jobs/<job-id>/output/` — Validated outputs kept until downloaded or purged after `output_retention_hours`.
- `logs/app.log` — Rotating log file with sensitive-field redaction.
- `settings.json` — Local preferences.
