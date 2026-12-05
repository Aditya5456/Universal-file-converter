# Universal File Converter

A local-first desktop file conversion utility with a React + Vite web interface and a Python + FastAPI backend.

## Local Processing and Privacy

All file inspection and conversion runs locally on your computer (`127.0.0.1` by default). The application does not send uploaded files to external conversion APIs, does not include telemetry or analytics, and does not require an internet connection after initial dependency installation. Local network exposure is disabled by default (`UFC_HOST` rejects non-loopback addresses).

## Main Features

- Drag-and-drop and keyboard-accessible batch file selection
- Content-first file type detection (magic bytes / container inspection, not file extensions alone)
- Registry-driven format picker showing only conversion routes verified and enabled for installed tools
- Per-file or shared compatible target selection with route-specific quality, resize, DPI, PDF password, delimiter, and compression options
- Persistent quick defaults for image quality and PDF render resolution, with per-file overrides
- Live local backend status and a responsive conversion workspace
- Background job execution with bounded concurrency, live WebSocket updates, cancellation, retry for failed items, and batch ZIP downloads
- Local SQLite metadata-only conversion history (originals and contents are not stored in history)
- Light, dark, and system theme options
- Automatic purge of expired job outputs under `%LOCALAPPDATA%\UniversalFileConverter`

## Screenshots

![The LocalConvert-inspired conversion workspace with backend status and quick settings](assets/converter-workspace.png)

## Supported Conversions

See [docs/CONVERSION_SUPPORT.md](docs/CONVERSION_SUPPORT.md) for the full route matrix.

On a clean Python environment (without optional external CLIs), **83 routes** are enabled out of **178 registered routes**:

- **Images (44 routes via Pillow):** `png`, `jpg`, `webp`, `bmp`, `tiff`, `gif`, `ico`
- **PDF (11 routes via PyMuPDF + Pillow):** `pdf -> txt|png|jpg`, `txt -> pdf`, `<image> -> pdf`
- **Documents (8 pure-Python routes + 23 optional Pandoc/LibreOffice routes):** `txt`, `md`, `html`, `docx`
- **Spreadsheets (6 pure-Python routes + 6 optional LibreOffice routes):** `csv`, `tsv`, `xlsx`
- **Presentations (6 optional LibreOffice routes):** `ppt`, `pptx`, `odp`
- **Audio & Video (60 optional FFmpeg/ffprobe routes):** `mp3`, `wav`, `flac`, `ogg`, `aac`, `m4a`, `mp4`, `avi`, `mov`, `mkv`, `webm`, `wmv`
- **Archives (14 routes via stdlib + `py7zr`):** `zip`, `tar`, `tgz`, `7z`, `gz`, single-file `-> zip|gz`, `gz -> bin`

## Architecture Overview

- `converters/`: Category converter modules, subprocess helpers, capability detection, and central route registry (`converters/registry.py`)
- `backend/app/`: FastAPI server, Host/Origin/CSRF middleware, inspection/job/history/settings/cleanup services, and WebSocket stream
- `frontend/`: React + Vite single-page interface. `App.jsx` coordinates state; `components/layout/` owns the application shell; `components/conversion/` owns the workspace, quick settings, file cards, and job queue; `services/` and `utils/` hold API and conversion-option logic.
- `scripts/`: Windows setup, launcher, dependency check, and manual temp cleanup scripts

## Prerequisites and Optional System Dependencies

- **Required:** Python 3.11+ (tested on Python 3.14.6) and Node.js + npm (tested on Node v26.3.1 / npm 11.16.0)
- **Optional CLI tools** (install separately and ensure they are on `PATH`, or configure `UFC_*_PATH` in `.env`):
  - **FFmpeg & ffprobe** for audio/video routes
  - **LibreOffice (`soffice`)** for legacy `.doc`/`.xls`/`.ppt`, `.odt`/`.ods`/`.odp`, and `.docx`/`.xlsx -> .pdf`
  - **Pandoc** for `.epub`/`.rtf`/extended document routes

## Windows Installation

```powershell
.\scripts\setup_windows.ps1
```

To check detected packages and optional tools at any time:

```powershell
.\.venv\Scripts\python.exe scripts\check_dependencies.py
```

## Running the Application

Production mode (serves the built `frontend/dist` bundle from FastAPI on `http://127.0.0.1:8765`):

```powershell
.\scripts\run_windows.ps1
```

Development mode (starts FastAPI on `127.0.0.1:8765` and Vite dev server on `127.0.0.1:5173`):

```powershell
.\scripts\run_windows.ps1 -Dev
```

Pass `-NoBrowser` to skip opening a browser tab automatically.
The backend automatically allows its configured loopback port as a browser origin, so the `-Port` option works with the production UI as well.

## Build and Test Commands

```powershell
# Backend tests
.\.venv\Scripts\python.exe -m pytest -q

# Frontend tests & production bundle
Push-Location frontend
npm test
npm run build
Pop-Location
```

## Common Conversion Examples

1. **PNG with transparency to JPEG:** Drop `.png`, choose `JPEG`, optionally pick a background hex color and quality (1–100); EXIF metadata is stripped by default.
2. **Multi-page PDF to PNG pages:** Drop `.pdf`, choose `PNG pages`, set page range (`1-3`) and DPI (`36–200`), then download the generated ZIP.
3. **Multi-sheet XLSX to CSV:** Drop `.xlsx`, leave worksheet as `__all__` (or specify a sheet name); formula-like cells are neutralized by default (`'`).

## Configuration and Storage Locations

- Copy `.env.example` to `.env` if you want to customize limits (`UFC_MAX_FILE_BYTES`, `UFC_MAX_CONCURRENT`, `UFC_OUTPUT_RETENTION_HOURS`, `UFC_FFMPEG_PATH`, etc.).
- Runtime data (SQLite history database, temporary job workspaces, logs, and `settings.json`) is stored outside the repository in `%LOCALAPPDATA%\UniversalFileConverter` (overridable via `UFC_DATA_DIR`).

## Troubleshooting

See [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

## Security Notes and Limitations

See [docs/SECURITY.md](docs/SECURITY.md). Summarized limitations:
- Scanned PDFs are not OCR'd during text extraction.
- Pure-Python `docx` routes extract/write paragraphs cleanly but do not reconstruct complex desktop layout (install LibreOffice for layout conversion).
- HEIC and SVG inputs are not enabled without `pillow-heif` / `cairosvg` + native Cairo.

## Third-Party Licenses and Contributing

- See [docs/DEPENDENCIES_AND_LICENSES.md](docs/DEPENDENCIES_AND_LICENSES.md) for Python, npm, and optional external tool licenses.
- Project source code is licensed under the [MIT License](LICENSE).
- Contributions are welcome via focused pull requests with matching tests and updated `docs/CONVERSION_SUPPORT.md` / `docs/TESTING.md` entries.
