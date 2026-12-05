# Universal File Converter — Complete AI Agent Build Specification

**Project type:** Local-first personal desktop utility (browser-based UI)  
**Primary platform:** Windows 10/11 64-bit  
**Architecture:** React + Vite frontend, Python + FastAPI backend  
**Processing model:** All file processing happens on the user's computer  
**License target:** MIT for the project code, with third-party licenses documented separately  
**Status:** Implementation brief and acceptance contract

---

## 0. Instructions to the AI coding agent

You are the lead full-stack engineer responsible for turning the existing workspace into a complete, reliable, locally running Universal File Converter. Treat this document as the project specification and acceptance contract, not merely as inspiration.

### 0.1 First action: inspect the workspace before changing anything

1. Identify the current working directory and inspect its contents recursively to a sensible depth.
2. Check whether this is already a Git repository. Run `git status`, inspect the current branch and recent commits, and identify uncommitted changes before editing.
3. Identify existing source code, dependencies, tests, project conventions, and any files that must be preserved.
4. Do not delete, overwrite, rename, or restructure existing user files merely to match the suggested structure. Reuse or carefully migrate useful work.
5. Do not assume the project is empty. Do not run destructive cleanup commands.
6. Before implementation, write a short inspection summary in `docs/WORKSPACE_ASSESSMENT.md` containing the existing structure, detected technologies, current Git state, reusable components, risks, and the implementation plan.
7. If the workspace is empty, create the project structure in Section 2. If it contains an existing project, adapt the structure while retaining useful files and documenting deviations.

### 0.2 Work independently and finish the implementation

- Do not stop after producing a plan, mockup, frontend-only prototype, or code snippets. Build the working application.
- Do not ask the user to make routine technical decisions. Choose sensible defaults, document them, and continue.
- If a dependency or optional system tool is unavailable, implement a clear capability check and graceful fallback. Do not falsely claim the associated conversion works.
- Work in small, coherent steps. After each major subsystem, run the relevant tests and fix failures before moving on.
- Do not silently skip a requested feature. Record any feature that cannot be implemented and explain the exact blocker and workaround in the final report.
- Keep the application usable during development. Avoid leaving broken imports, non-functional buttons, placeholder pages, fake progress, or dead-end controls.
- Do not claim a conversion is supported until it has a real implementation and a test that validates the produced output.
- Do not claim tests passed unless they were actually executed in the current workspace. Clearly distinguish passed, failed, skipped, and not-run tests.

### 0.3 Engineering priorities

Apply these priorities in order:

1. Correctness and data safety.
2. Local-only privacy and security.
3. Reliable conversion results and truthful capability reporting.
4. Clear error handling and recovery.
5. Good user experience and accessibility.
6. Maintainability, documentation, and GitHub readiness.
7. Performance improvements that do not compromise correctness.

### 0.4 Strict non-goals

This is a personal local utility, not a SaaS product. Do not add:

- Payments, subscriptions, billing, or licensing gates.
- User accounts, authentication screens, or multi-tenant features.
- Cloud storage, remote conversion APIs, or file uploads to third-party services.
- Analytics, telemetry, tracking pixels, advertising, or crash-report uploads.
- An application database hosted remotely.
- A requirement for an internet connection during normal conversion use.

Internet access may be used by the developer during initial dependency installation or updates. Runtime file conversion must not depend on internet access.

---

## 1. Product vision and scope

Build a polished, dependable Universal File Converter that runs entirely on the user's computer. The user opens a local web interface, drops one or more files into it, selects a compatible output format, adjusts optional settings, starts conversion, monitors progress, and downloads the results.

The application should feel like a focused desktop utility rather than an administrative dashboard. It should be simple for common conversions and expose advanced settings only when they make sense for the selected file type.

### 1.1 Core user journey

1. User starts the local application using a documented script or command.
2. The app opens in the default browser, preferably automatically.
3. User drops files into the upload area or selects them with Browse.
4. The app identifies each file's actual type using content inspection where practical, not extension alone.
5. The app lists only valid output formats for that file and the current machine's installed capabilities.
6. User chooses an output format and optional conversion settings.
7. User starts conversion. Each file receives a real job status and progress information when the underlying converter provides it.
8. The backend validates the request, converts the file in an isolated temporary workspace, validates the output, and marks the item completed or failed.
9. User downloads an individual result or all completed results as a ZIP package.
10. A local history entry records conversion metadata. Original input files remain unchanged.
11. Temporary working files are removed according to the cleanup policy.

### 1.2 Required user-facing capabilities

- Drag-and-drop file selection.
- Browse files control.
- Multiple-file selection and batch conversion.
- Automatic input type detection and a visible detected type.
- Per-file output format selection, or a shared output selection when all selected files are compatible.
- Compatible-output filtering based on actual installed tools and implemented converters.
- Conversion queue with queued, validating, processing, completed, failed, and cancelled states.
- Real progress where available; otherwise show an honest indeterminate state rather than invented percentages.
- Download individual completed results.
- Download completed batch results as a ZIP archive.
- Clear error explanations with actionable suggestions.
- Light, dark, and system theme options.
- Locally persisted conversion history.
- Quality and other relevant conversion settings.
- Automatic cleanup of expired temporary files.
- Responsive layout and keyboard accessibility.
- Dependency/capability status screen or panel.

### 1.3 Helpful optional features

Implement these after the reliable core is complete:

- File preview for image and PDF inputs.
- Image resizing and compression settings.
- PDF page range selection and PDF page-to-image export.
- Audio bitrate, sample rate, and channel settings.
- Video resolution, codec, and quality presets.
- Spreadsheet worksheet selection.
- Remember last-used settings per category.
- Search and filter conversion history.
- Retry failed conversion.
- Cancel queued or running jobs safely.
- Copy output path / open output folder (only through a safe, explicit local action).

Do not delay the core application to implement optional features.

---

## 2. Workspace and target project structure

Use this as the target structure for a clean workspace. Adapt it when an existing repository has a sound convention.

```text
universal-file-converter/
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── app/
│   │   ├── components/
│   │   │   ├── upload/
│   │   │   ├── conversion/
│   │   │   ├── history/
│   │   │   ├── settings/
│   │   │   └── ui/
│   │   ├── hooks/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── styles/
│   │   ├── types/
│   │   ├── utils/
│   │   ├── App.jsx
│   │   └── main.jsx
│   ├── package.json
│   ├── vite.config.js
│   └── README.md (optional frontend-specific notes)
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── routes/
│   │   │   └── dependencies.py
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   ├── logging.py
│   │   │   └── security.py
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   │   ├── capability_service.py
│   │   │   ├── detection_service.py
│   │   │   ├── job_service.py
│   │   │   ├── history_service.py
│   │   │   └── cleanup_service.py
│   │   ├── utils/
│   │   └── main.py
│   └── tests/ (backend-specific tests if preferred)
│
├── converters/
│   ├── base.py
│   ├── registry.py
│   ├── pdf_converter.py
│   ├── image_converter.py
│   ├── document_converter.py
│   ├── spreadsheet_converter.py
│   ├── presentation_converter.py
│   ├── audio_converter.py
│   ├── video_converter.py
│   └── archive_converter.py
│
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── security/
│   ├── fixtures/
│   └── conftest.py
│
├── assets/
├── docs/
│   ├── WORKSPACE_ASSESSMENT.md
│   ├── ARCHITECTURE.md
│   ├── CONVERSION_SUPPORT.md
│   ├── SECURITY.md
│   ├── TESTING.md
│   └── TROUBLESHOOTING.md
│
├── scripts/
│   ├── setup_windows.ps1
│   ├── run_windows.ps1
│   ├── check_dependencies.py
│   └── clean_temp.py
│
├── data/                 # runtime only; never commit user files
├── temp/                 # runtime only; ignored by Git
├── .env.example
├── .gitignore
├── LICENSE
├── README.md
├── requirements.txt
└── pyproject.toml         # optional; use if it improves packaging/test configuration
```

### 2.1 Structure rules

- Keep conversion logic out of API route functions.
- Keep API request/response schemas separate from conversion implementation.
- Keep each converter category in its own module.
- Centralize supported conversion declarations in a registry. Do not duplicate a hardcoded format matrix in React.
- Keep runtime data outside source modules. Use a platform-appropriate user data directory when practical, configurable for development.
- Do not commit uploads, converted files, generated previews, local history databases, logs containing user filenames, or temporary files.
- Keep `requirements.txt` at the repository root as the canonical Python dependency installation file unless the inspected repository already uses a deliberate alternative. If backend dependencies are split, document a single setup path clearly.

---

## 3. Technology stack and implementation choices

### 3.1 Frontend

- React with Vite.
- JavaScript or TypeScript. Prefer TypeScript for safer API and conversion-state models if the agent can implement it cleanly; otherwise use modern JavaScript with JSDoc types.
- Tailwind CSS or a small, consistent CSS design system. Avoid bringing in a large component framework without a clear benefit.
- Lucide icons or another permissively licensed icon library; document its license.
- Use the browser Fetch API for REST requests and WebSocket for job updates.
- Use IndexedDB or localStorage only for non-sensitive UI preferences if needed. The authoritative conversion history belongs in the local backend database.

### 3.2 Backend

- Python 3.11 or newer, subject to compatibility of selected packages.
- FastAPI and Uvicorn.
- Pydantic models for request/response validation.
- `python-multipart` for multipart file uploads.
- SQLite for local metadata/history only. Do not store uploaded file contents in SQLite.
- A small background job mechanism using asyncio or a bounded thread/process executor. Do not introduce Redis, Celery, or another server unless a demonstrated need exists.
- Pytest for backend and integration tests.

### 3.3 Conversion tools

Use the following open-source tools where appropriate. Check the current machine for executable availability and codec support at runtime.

| Tool/library | Purpose | Required behavior |
|---|---|---|
| Pillow | Raster image processing | Verify installed format support; preserve or explicitly explain metadata/animation behavior |
| PyMuPDF (`pymupdf`) | PDF reading, text extraction, rasterization, basic PDF processing | Open and validate output PDFs; handle encrypted PDFs explicitly |
| FFmpeg + ffprobe | Audio/video conversion and metadata | Detect executable and required encoders/decoders; use safe argument lists and timeouts |
| LibreOffice headless | Office document and presentation conversion | Detect executable; use isolated user profile and temporary output folder |
| Pandoc | Document structure conversions | Detect executable; use only supported input/output pairs |
| OpenPyXL | XLSX reading/writing | Use for XLSX; do not claim legacy XLS support from OpenPyXL |
| Pandas | Tabular data transformations | Use controlled type inference and clear handling of multiple sheets |
| `python-calamine` (optional) | Read legacy spreadsheet formats when available | Use only if it is installed and verified; otherwise use LibreOffice |
| `python-magic` or platform MIME tools (optional) | File signature/type detection | Treat as an additional signal, not the only validation |
| `platformdirs` | Platform-specific user data directories | Keep runtime data outside the repository |
| `defusedxml` (where XML parsing is needed) | Safer XML parsing | Do not parse untrusted XML with unsafe defaults |
| `cairosvg` (optional) | SVG rasterization | SVG support appears only if dependency is available and tested |
| `pillow-heif` (optional) | HEIC/HEIF decoding | HEIC support appears only if installed and verified |
| `py7zr` or 7-Zip executable (optional) | 7Z archive support | Do not show 7Z operations if neither is available |
| `pdf2docx` (optional) | PDF to DOCX | Must be separately validated; clearly disclose layout limitations |

Do not silently install system executables from inside the app. Provide installation instructions and a dependency checker instead.

---

## 4. Local-only runtime architecture

### 4.1 Process model

- FastAPI binds to `127.0.0.1` only by default.
- The frontend is served by Vite during development. For normal use, either serve the built frontend from FastAPI or provide a documented local launcher that starts both services.
- The app must not bind to `0.0.0.0` by default.
- The app should open the browser at a local address such as `http://127.0.0.1:<port>` when launched through the provided script. Do not open a browser unexpectedly when imported in tests.
- Do not require internet access after setup.
- Do not make external HTTP requests during conversion.

### 4.2 Runtime storage

Prefer a platform-specific application data directory, for example a directory under `%LOCALAPPDATA%` on Windows. Make the location configurable for development and tests.

Suggested runtime layout:

```text
<app-data>/
├── database/
│   └── history.sqlite3
├── jobs/
│   └── <job-id>/
│       ├── input/       # temporary copied upload
│       ├── output/      # generated output until downloaded/expired
│       └── work/        # converter scratch files
├── previews/
├── logs/
└── settings.json
```

Do not save the source file in permanent history. Keep uploaded inputs only for the duration needed by the conversion job unless the user explicitly chooses a future feature that retains originals.

### 4.3 Local data retention

- History stores metadata only: original display name, detected type, output type, timestamp, byte sizes, status, duration, and a safe error summary.
- History must not store file contents or file previews by default.
- Completed output files may be retained for a configurable local period, with a clear cleanup policy. Provide a way to clear history and generated files.
- Temporary working files must be deleted after completion/failure/cancellation, except for a short configurable retention window when needed for reliable download. Document the behavior.
- Cleanup must never delete arbitrary files outside the app-owned runtime root.
- Handle application restarts: mark interrupted jobs appropriately and clean stale job folders safely.

---

## 5. Conversion registry and truthful support reporting

This is one of the most important design requirements.

### 5.1 Registry-driven architecture

Create a central conversion registry that describes each implemented conversion route. A conversion route is a specific input format, output format, converter function/adapter, dependencies, supported options, and validation strategy.

A route should conceptually contain:

```python
ConversionRoute(
    category="image",
    input_format="png",
    output_format="webp",
    converter=convert_image,
    required_tools=["pillow"],
    optional_tools=[],
    options_schema={"quality": "integer 1..100"},
    validate_output=validate_image,
    notes="Raster conversion; transparency preserved when supported.",
)
```

This is illustrative. Use appropriate typed classes/dataclasses and avoid a brittle registry of arbitrary callables if a cleaner design is available.

### 5.2 Capability detection

At startup and on request, detect:

- Python package availability and versions.
- FFmpeg and ffprobe executable paths and versions.
- Required FFmpeg encoders/decoders for each route.
- LibreOffice executable and version.
- Pandoc executable and version.
- 7-Zip or py7zr availability.
- Optional HEIC and SVG libraries.

Cache detection results for a reasonable interval; provide a refresh control. Never block the UI indefinitely while checking a dependency.

### 5.3 API-driven supported format list

The frontend must retrieve supported conversions from the backend. Do not maintain a separate frontend list that can become inaccurate.

Return only routes that are:
1. Implemented in code.
2. Enabled by installed dependencies and required codecs.
3. Not disabled by platform constraints.
4. Covered by applicable tests or explicitly marked experimental (experimental routes should not be presented as normal supported conversions).

For every visible format, show a useful label and, where relevant, a limitation note.

### 5.4 No all-to-all assumptions

Do not imply every format can convert to every other format. Compatibility is based on explicit tested routes. For example, a PDF may offer TXT and page images even if PDF-to-DOCX is unavailable. A DOCX may offer PDF, ODT, HTML, TXT, or EPUB only when each route is implemented and verified.

### 5.5 Conversion support documentation

Maintain `docs/CONVERSION_SUPPORT.md` with:

- Category.
- Input format.
- Output format.
- Converter implementation.
- Required dependencies.
- Tested status.
- Known fidelity/metadata limitations.
- Whether the route is enabled by default, optional, or unavailable.

The runtime capability endpoint must agree with this registry. Documentation must not claim an untested route is supported.

---

## 6. Supported format scope and conversion behavior

Implement practical routes rather than a theoretical cross-product of all extensions. The following is the target scope. The agent must verify every enabled route on the actual development environment and keep capability output accurate.

### 6.1 PDF

Requested formats: PDF, DOCX, TXT, JPG, PNG.

Practical routes:

- PDF → TXT: extract text page by page with PyMuPDF. Preserve page boundaries or add page separators. Explain that scanned/image-only PDFs may produce little or no text without OCR.
- PDF → PNG/JPG: render selected/all pages at a chosen DPI. For one page, return one image; for multiple pages, package images in a ZIP with stable page numbering. Avoid silently dropping pages.
- PDF → PDF: only offer if implementing a real operation such as compression, page extraction/reordering, rotation, or merge. Do not present a no-op as conversion.
- PDF → DOCX: optional route using a dedicated converter such as `pdf2docx`. It must have an integration test and a clear warning that complex layouts, columns, tables, and scans may not be preserved. Do not claim OCR support unless implemented.
- DOCX/TXT/JPG/PNG → PDF is handled in the relevant document/image converter via LibreOffice or a tested PDF-generation path.

PDF settings:

- Page range, DPI, image format, JPEG quality, and optional password field for encrypted PDFs (never log the password).
- Reject malformed files and handle encrypted PDFs with a specific error.
- Validate generated PDFs by reopening them with PyMuPDF and checking page count.

### 6.2 Documents

Requested formats: DOC, DOCX, TXT, RTF, ODT, HTML, EPUB, MD.

Use Pandoc for compatible structured text/document conversions and LibreOffice for office formats and routes it handles more faithfully. Route selection should prefer the converter best suited to the file type.

Requirements:

- Implement explicit, tested routes only.
- Legacy DOC input/output relies on LibreOffice availability; do not claim Pandoc alone provides complete DOC support.
- Markdown and plain text conversions should preserve text content and use predictable encoding (UTF-8).
- HTML conversions must handle or remove unsafe embedded scripts when rendering or previewing. Conversion is not permission to execute HTML.
- EPUB conversions should preserve chapters and metadata as far as the underlying tool supports.
- LibreOffice must run headlessly with a unique temporary user profile for each concurrent job to avoid profile lock conflicts.
- Use subprocess argument arrays, never `shell=True`.
- Validate output existence, non-zero size, and format-specific readability.

### 6.3 Images

Requested formats: JPG/JPEG, PNG, WEBP, GIF, BMP, TIFF, ICO, SVG, HEIC.

Core Pillow routes should include common tested raster conversions. Optional formats appear only when supported by installed libraries.

Requirements:

- Normalize JPG and JPEG aliases in the registry while preserving a sensible output extension.
- Correctly handle RGB, RGBA, grayscale, palette, and CMYK inputs. Convert modes deliberately for formats that do not support alpha.
- Never silently discard transparency: warn when converting transparent images to JPG and offer a background color setting.
- Add quality controls where meaningful (JPEG and WebP, for example), and preserve aspect ratio during resize.
- Handle EXIF orientation before saving. Provide a deliberate metadata policy; by default avoid copying potentially sensitive metadata unless necessary and documented.
- Animated GIF input must not be silently reduced to its first frame. Either preserve animation for compatible output routes or clearly label a first-frame-only route. If exporting frames, package the numbered frames in a ZIP.
- TIFF multi-page behavior must be explicit.
- SVG must be treated as untrusted XML. Do not execute scripts or external resources. Rasterize only using a safe, installed library and test it.
- HEIC requires an installed decoder plugin such as `pillow-heif`; otherwise hide HEIC input routes and explain the missing dependency.
- Validate outputs by reopening with Pillow and checking dimensions, frame count where relevant, and actual detected format.

### 6.4 Audio

Requested formats: MP3, WAV, AAC, FLAC, OGG, M4A.

Use FFmpeg/ffprobe.

Requirements:

- Inspect input duration, codec, sample rate, channel count, and container using ffprobe.
- Implement actual encoder/container combinations. Examples: MP3 with an available MP3 encoder, WAV with supported PCM codec, FLAC with FLAC encoder, OGG with Vorbis or another explicitly declared codec, AAC in a compatible AAC container, and M4A using an appropriate AAC codec.
- Do not assume an encoder exists simply because FFmpeg is installed. Query available encoders and hide routes that need unavailable encoders.
- Provide relevant options: bitrate/quality preset, sample rate, channels, and optional trim range if implemented.
- Do not upsample audio and imply improved quality. Explain that lossy-to-lossless conversion does not restore lost information.
- Report progress from FFmpeg when practical. Otherwise show an honest indeterminate spinner.
- Validate with ffprobe and check duration is plausible relative to input and requested trim.

### 6.5 Video

Requested formats: MP4, AVI, MOV, MKV, WEBM, WMV.

Use FFmpeg/ffprobe.

Requirements:

- Inspect streams, duration, resolution, frame rate, video codec, audio codec, and rotation metadata.
- Provide sensible presets such as Fast, Balanced, and High Quality. Make codec, resolution, and quality options available only where appropriate.
- Preserve audio streams when possible. If a target container cannot carry a source codec, transcode or explain the issue rather than silently dropping audio.
- Support video-only and audio-only source files where meaningful, with clear output choices.
- Handle orientation metadata and avoid accidental sideways output.
- Do not upscale by default. Offer common downscale presets while preserving aspect ratio.
- Use FFmpeg progress output if available. Enforce a configurable timeout and allow safe cancellation.
- Validate output using ffprobe, including expected streams and non-zero duration.
- Some formats/codecs (especially WMV) may not be available in every FFmpeg build. Capability detection must control visibility.

### 6.6 Spreadsheets

Requested formats: XLS, XLSX, CSV, ODS, TSV.

Use OpenPyXL and Pandas for XLSX and delimited text. Use LibreOffice or another verified engine for legacy XLS and ODS where required.

Requirements:

- Never claim OpenPyXL reads or writes legacy XLS.
- Define default worksheet behavior. For workbook-to-CSV/TSV, either let the user select a sheet or export all sheets as individually named files in a ZIP. Do not silently export only the first sheet without telling the user.
- Preserve sheet names where possible and sanitize output filenames.
- Handle delimiters and encodings deliberately. Provide delimiter selection where relevant.
- Handle formulas carefully: document whether formulas or calculated values are exported. LibreOffice recalculation may be needed for cached values.
- Preserve dates, numbers, and leading zeros where possible. Avoid uncontrolled type inference when reading CSV.
- Validate outputs by reopening the workbook or parsing the CSV/TSV and checking sheet/row structure.
- Protect against formula injection when generating CSV intended for spreadsheet applications; document the behavior and provide a safe export default.

### 6.7 Presentations

Requested formats: PPT, PPTX, ODP, PDF.

Use LibreOffice headless for practical presentation conversions.

Requirements:

- Do not assume Pandoc is a complete replacement for PowerPoint layout conversion.
- Validate output PDF page count and ensure PPTX/ODP output can be opened by the appropriate library or LibreOffice.
- Note that fonts, animations, embedded media, transitions, and proprietary features may change.
- Run each LibreOffice job with its own temporary profile.

### 6.8 Archives

Requested formats: ZIP, TAR, GZ, 7Z.

Use Python `zipfile` and `tarfile` for formats they support. Use `py7zr` or a detected 7-Zip executable for 7Z.

Requirements:

- Distinguish archive creation from archive repackaging and compression/decompression. `.gz` usually compresses one file; `.tar.gz` is a tar archive compressed with gzip. Explain this in the UI.
- Offer extraction to a controlled app-owned directory only if extraction is implemented.
- Prevent path traversal (`../`, absolute paths, drive prefixes, UNC paths, symlink escapes).
- Enforce limits on total uncompressed bytes, number of entries, nesting depth, and compression ratio to reduce archive-bomb risk.
- Never extract executable files automatically or launch extracted files.
- Reject suspicious entries and report them safely.
- Validate archive integrity by listing/testing the output with the matching library or tool.
- Do not list 7Z conversions unless the installed 7Z implementation is verified.

### 6.9 Route implementation policy

For each specific pair, define:

- Accepted input extensions and signature checks.
- Converter function and required dependencies.
- Supported options and their validation bounds.
- Output naming rules.
- Output validation function.
- Known fidelity limitations.
- Integration test fixture and assertions.

The initial release may have fewer supported pairs than the user's requested list. Accuracy is more important than the number of listed formats. Add routes in later milestones as they are implemented and tested.

---

## 7. Backend API contract

The exact route names can vary slightly if the design is coherent, but the following responsibilities must exist. Document the final API in `docs/ARCHITECTURE.md` or an OpenAPI note.

### 7.1 Health and capabilities

- `GET /api/health` — app status, version, and whether the service is ready.
- `GET /api/capabilities` — installed dependency status, versions, warnings, and optional refresh.
- `GET /api/formats` — implemented and currently enabled conversion routes grouped by category.
- `GET /api/formats/{category}` — optional category-specific route list.

Each format route response should include source format, target format, category, relevant option schema, dependency status, limitation notes, and enabled state.

### 7.2 Job creation and progress

- `POST /api/jobs` — create one or more conversion items. Accept multipart files and a JSON metadata field mapping each file index to a target format and options. Validate the number of target entries against the number of uploaded files.
- `GET /api/jobs/{job_id}` — return job and per-file item status.
- `GET /api/jobs` — optional list of current/recent jobs.
- `WS /api/ws/jobs/{job_id}` — stream status/progress updates when WebSockets are implemented.
- `POST /api/jobs/{job_id}/cancel` — cancel queued/running work safely.
- `POST /api/jobs/{job_id}/retry` — optional retry of failed items, after validating they still have required input data.

Job states:

`queued → validating → processing → completed | failed | cancelled`

A batch job should contain per-file item states. One failed file must not erase completed outputs from other files.

### 7.3 Downloads

- `GET /api/jobs/{job_id}/items/{item_id}/download` — download one completed output with a safe content-disposition filename.
- `GET /api/jobs/{job_id}/download-all` — create/download a ZIP of completed outputs only, using safe filenames and avoiding collisions.
- `GET /api/jobs/{job_id}/items/{item_id}/preview` — optional safe preview for supported image/PDF outputs.

Never accept a filesystem path from the client as the download target. Resolve the file by an opaque server-side ID within the app-owned storage root.

### 7.4 History and settings

- `GET /api/history` — paginated/sortable local metadata history.
- `DELETE /api/history` — clear history metadata, with explicit behavior about generated output files.
- `DELETE /api/history/{entry_id}` — delete one entry and its app-owned output if the user confirms in the UI.
- `GET /api/settings` and `PUT /api/settings` — optional local settings such as theme, cleanup retention, default output directory, and conversion defaults.

### 7.5 API error format

Use a consistent JSON error shape, for example:

```json
{
  "error": {
    "code": "UNSUPPORTED_CONVERSION",
    "message": "This output format is not available for the selected file.",
    "details": "LibreOffice is not installed, so this route is disabled.",
    "retryable": false
  }
}
```

Do not expose internal absolute paths, stack traces, environment variables, command lines containing secrets, or raw temporary filenames to the UI. Log detailed diagnostics locally with appropriate sanitization.

---

## 8. Job processing and conversion lifecycle

Implement a reliable lifecycle instead of putting conversion work directly in the HTTP request handler.

### 8.1 Upload validation

For every uploaded file:

1. Enforce maximum file size and batch size from configuration.
2. Normalize and sanitize the display filename. Do not use the user-provided name as a filesystem path.
3. Generate an unpredictable internal ID and a safe internal filename.
4. Store the upload only inside the app-owned job directory.
5. Determine actual file type using extension, MIME hints, file signature/magic bytes, and format-specific parser validation where practical.
6. Reject mismatches or ask for explicit confirmation where an allowed ambiguous format makes that reasonable.
7. Reject unsupported or dangerous input types.
8. Do not execute uploaded content.

### 8.2 Conversion execution

1. Resolve the requested route from the registry.
2. Recheck dependency availability if the cache is stale.
3. Validate all user options with strict bounds.
4. Create a dedicated per-item working directory.
5. Invoke the converter through a well-defined interface.
6. Apply CPU, memory, file-size, concurrency, and timeout controls where practical.
7. Capture converter output for local diagnostics, but sanitize it before showing any message to the user.
8. Update progress only from genuine converter progress or known stages. Do not invent percentages.
9. Validate the generated output with the route-specific validator.
10. Move or atomically rename validated output into the app-owned result directory.
11. Record metadata in SQLite.
12. Clean input and intermediate working files according to policy.

### 8.3 Concurrency

- Set a conservative default concurrency limit (for example, two or three CPU-heavy conversions at a time) and make it configurable.
- Avoid running multiple LibreOffice jobs against the same user profile. Use a unique temporary profile per job.
- Avoid reading all large uploads into memory at once; stream uploads to disk with limits.
- Do not run unbounded subprocesses or unbounded background tasks.

### 8.4 Cancellation and failure recovery

- Cancellation must terminate the relevant process tree where possible, then clean the job's temporary directory.
- Mark the item cancelled rather than failed when user cancellation is the cause.
- A converter failure must not corrupt or delete the original source file.
- Handle application shutdown and restart gracefully. Stale running jobs should be marked interrupted/failed on startup, and stale temp folders should be safely cleaned.

---

## 9. Frontend user experience specification

### 9.1 Visual direction

Create a clean, modern, calm interface. It should resemble a high-quality desktop utility, not a generic admin panel.

Suggested visual direction:

- Neutral background with restrained accent color.
- Clear typography and generous spacing.
- Rounded but not excessively pill-shaped cards.
- Strong contrast and visible keyboard focus.
- Light/dark/system theme.
- Subtle transitions; avoid excessive animation.
- Responsive layout for laptop and smaller browser windows.

Do not copy an existing commercial application's brand, logo, or exact screen layout. Create an original visual identity and simple app mark.

### 9.2 Main screen layout

A suggested main layout:

- Top bar: app name/logo, theme control, settings, capability status.
- Main heading: “Convert files locally” or similar, with a short privacy statement.
- Large drag-and-drop upload zone with Browse button and supported file-size guidance.
- Selected files list showing file icon/type, filename, size, detected format, output selector, and remove action.
- Advanced settings area that changes according to the selected converter category.
- Primary Convert button and a clear count of selected/valid files.
- Conversion queue with status, progress, and item actions.
- Recent conversions/history section or separate navigation tab.

### 9.3 Required UI states

Design and implement:

- Empty state.
- Drag-over state.
- Files selected and detected.
- Unsupported file state.
- No compatible output state.
- Dependency missing state.
- Waiting/queued state.
- Validating state.
- Processing state with real or indeterminate progress.
- Completed state with download action.
- Failed state with concise reason and retry where possible.
- Cancelled state.
- Partial batch success state.
- API unavailable/backend stopped state with a useful recovery instruction.
- Empty history and populated history states.

### 9.4 Format picker

- Group formats by category (PDF, Documents, Images, Audio, Video, Spreadsheets, Presentations, Archives).
- Show only outputs returned by `/api/formats` for that file.
- Explain why a category or format is unavailable where possible, e.g. “Install LibreOffice to enable this route.”
- Use per-file targets for mixed batches. If a shared target is selected, apply it only to compatible files and make the affected count explicit.
- Prevent starting a job with no valid conversion items.

### 9.5 Advanced settings

Display only settings relevant to the selected conversion:

- Image: quality, resize dimensions, preserve aspect ratio, background color for transparency-to-JPEG, metadata policy.
- PDF: page range, DPI, image output type, JPEG quality, optional password input for encrypted PDFs.
- Audio: bitrate or quality preset, sample rate, channels, trim range if supported.
- Video: quality preset, output resolution, codec/container options if available, keep/remove audio.
- Spreadsheet: worksheet selection, delimiter, encoding, all-sheets-as-ZIP behavior.
- Archive: archive mode, compression level, extraction safety summary.
- Documents/presentations: page/layout or format-specific options only if implemented.

All option limits must be validated on both frontend and backend. The backend is authoritative.

### 9.6 Batch behavior

- Allow multiple files to be selected and removed individually.
- Show per-file target format and status.
- Allow the user to convert compatible files in one action.
- Do not fail an entire batch because one file is unsupported; clearly mark unsupported items and let the user remove them or process the valid items.
- Display “N completed, N failed, N skipped” when a batch ends.
- Offer Download All only if at least one output completed.
- Avoid filename collisions by adding a stable suffix to output names.

### 9.7 History

History fields:

- Original filename.
- Input format.
- Output format.
- Date/time in local timezone.
- Original and output file sizes.
- Status and duration.
- Download action if the output is still retained.

Do not show a broken download control if the output has expired. Show “Output expired” or remove the action.

### 9.8 Accessibility

- All buttons and controls need accessible names.
- Drop area must also work through Browse and keyboard.
- Use semantic landmarks and heading hierarchy.
- Visible focus indicator.
- Do not communicate status through color alone.
- Respect reduced-motion preferences.
- Ensure adequate text/background contrast.

---

## 10. Privacy and security requirements

Security is part of correctness. Uploaded documents are untrusted input.

### 10.1 Network and privacy

- Bind only to loopback (`127.0.0.1`) by default.
- Configure CORS to the exact local frontend origin(s) used by the app. Do not use `*` with credentials.
- Validate the Host and Origin headers as appropriate to mitigate DNS rebinding and cross-site requests to localhost.
- Use a per-launch local session/CSRF token or an equivalent protection for state-changing requests if feasible, especially if a browser can reach the local API from other sites.
- No analytics, remote logging, third-party upload, external conversion endpoint, or tracking.
- No telemetry by default. Do not add a hidden opt-out; there should be no telemetry.
- Do not place personal file contents, secrets, or full absolute paths in logs.

### 10.2 Filesystem safety

- Use app-owned directories only.
- Never concatenate raw client filenames into paths.
- Resolve paths and verify they remain under the intended root before reading/deleting/downloading.
- Reject path traversal, absolute paths, UNC paths, drive-prefix tricks, null bytes, and symlink escape attempts.
- Do not delete any path that is not verified to be inside the app-owned runtime root.
- Use unique random job and item IDs.

### 10.3 Subprocess safety

- Use `subprocess.run`/`Popen` with argument arrays and `shell=False`.
- Do not interpolate filenames into shell commands.
- Set explicit working directories and environment variables where needed.
- Use timeouts and terminate child processes on cancellation.
- Limit output capture to avoid unbounded memory use.
- Never execute a converted or uploaded file.
- Use isolated LibreOffice user profiles per job.

### 10.4 Input validation and resource limits

Provide configurable defaults for:

- Maximum file size.
- Maximum number of files per batch.
- Maximum total bytes per batch.
- Maximum conversion time.
- Maximum concurrent jobs.
- Maximum PDF page count or render DPI where appropriate.
- Maximum image pixel dimensions.
- Maximum archive entries and expanded size.
- Maximum archive compression ratio.

Reject decompression bombs, excessively large images, malformed PDFs, and suspicious archive contents with clear errors.

### 10.5 Content handling

- Do not render untrusted HTML, SVG, or document content in a privileged application context.
- Escape filenames and error messages before rendering them.
- Do not use file extensions as proof of content type.
- Avoid retaining EXIF location data by default when creating image outputs unless explicitly selected.
- Do not log PDF passwords or other sensitive option values.

### 10.6 Dependency and license hygiene

- Use open-source dependencies where practical.
- Record third-party dependencies and their licenses in `docs/DEPENDENCIES_AND_LICENSES.md`.
- Do not bundle a system binary or font unless its redistribution terms are understood and documented.
- Include the project MIT License, but do not imply that FFmpeg, LibreOffice, Pandoc, codecs, or all libraries are themselves MIT-licensed.

---

## 11. Configuration and dependency management

### 11.1 Configuration

Use a typed settings module with safe defaults. Support environment variables or a local config file for:

- Host and port (host remains loopback by default).
- App data directory.
- Temporary directory.
- Maximum upload size and batch limits.
- Job concurrency.
- Process timeout.
- Output retention and temp cleanup age.
- FFmpeg, ffprobe, LibreOffice, Pandoc, and 7-Zip executable paths when auto-detection fails.
- Development mode / CORS origin.

Provide `.env.example` with placeholders only. Do not store secrets in it. The app should not need API keys.

### 11.2 Dependency checker

Provide `scripts/check_dependencies.py` and an in-app capability panel. It should:

- Detect Python package dependencies.
- Detect executable paths and versions.
- Check required FFmpeg encoders/decoders for each registered route.
- Explain exactly which features are enabled or unavailable.
- Suggest the correct local installation/documentation path without downloading installers automatically.
- Exit with a useful status code for missing required dependencies versus missing optional dependencies.

### 11.3 Windows setup scripts

Provide a PowerShell setup script that:

1. Checks Python and Node versions.
2. Creates a virtual environment if one does not exist.
3. Installs Python requirements.
4. Installs frontend npm dependencies.
5. Checks for FFmpeg, LibreOffice, Pandoc, and optional 7-Zip/HEIC/SVG support.
6. Prints manual installation steps for missing system dependencies.
7. Does not change system PATH silently or install unknown binaries.

Provide a run script that starts backend and frontend or runs the built local application. Handle Ctrl+C and child process shutdown cleanly.

Optionally provide equivalent macOS/Linux notes, but Windows is the primary tested platform.

---

## 12. Testing strategy and verification contract

No format is supported merely because a function returns without throwing an exception. Test outputs by reopening/parsing them and checking meaningful properties.

### 12.1 Test layers

**Unit tests**

- Registry route lookup and capability filtering.
- File type detection and extension normalization.
- Filename sanitization and safe path resolution.
- Option validation and bounds.
- Output naming and collision handling.
- Cleanup safety.
- Job state transitions.
- Error mapping and sanitization.

**Integration tests**

- Each enabled input/output conversion route.
- Converter executable absence behavior.
- Invalid/corrupt input behavior.
- Multi-file jobs and partial batch failure.
- Output validation.
- Download endpoints.
- History persistence.

**Security tests**

- Path traversal filenames.
- Archive traversal entries.
- Archive bomb thresholds.
- Oversized upload and batch rejection.
- Malicious/unsupported extension and signature mismatch.
- HTML/SVG preview safety.
- Client-supplied path cannot access arbitrary files.
- Host/Origin/CORS restrictions.
- Subprocess argument injection attempts.

**Frontend tests**

- Upload/drop state.
- Format picker filters by backend capabilities.
- Per-file target selection.
- Progress/status rendering.
- Partial batch success.
- Download actions.
- Theme persistence.
- Empty/error/backend-unavailable states.

### 12.2 Test fixtures

Generate small, synthetic fixtures in tests rather than including private user documents. Include:

- Simple text document.
- Small image with transparency and EXIF orientation where practical.
- Small animated GIF.
- Simple multi-page PDF with known text.
- Small spreadsheet with multiple sheets and dates/leading zeros.
- Short generated audio samples.
- Short generated video sample when FFmpeg is available.
- Small ZIP/TAR archives, including a malicious traversal fixture.
- Simple presentation file if LibreOffice is available.

Fixtures must be small and redistributable. Never place personal files in tests.

### 12.3 Validation examples

- Image: reopen output with Pillow; assert actual format, dimensions, frame count, and expected mode/transparency behavior.
- PDF: reopen with PyMuPDF; assert page count and expected extracted text or renderability.
- DOCX: open with `python-docx` or LibreOffice; inspect expected text.
- Spreadsheet: reopen with OpenPyXL/Pandas/LibreOffice; assert sheet names and cell values.
- Audio/video: inspect output using ffprobe; assert stream type, duration, dimensions/sample rate as relevant.
- Archive: test/list archive and verify entry names and contents without unsafe extraction.
- EPUB: inspect ZIP structure and required package metadata where practical.

### 12.4 External-tool tests

If a system tool is not installed in the developer environment:

- Mark only tests requiring that tool as skipped with a specific reason.
- Keep those routes disabled in runtime capabilities.
- Do not count skipped tests as passed.
- Include exact installation guidance in troubleshooting documentation.

If the agent can install a missing dependency safely in the environment and is authorized to do so, it may do so, but must not silently modify system configuration.

### 12.5 Required test reports

Create `docs/TESTING.md` with:

- Exact commands executed.
- Environment/tool versions.
- Pass/fail/skip counts.
- Conversion pairs actually tested.
- Output validation method for each route.
- Known test gaps and reasons.

Run at least:

```bash
python -m pytest -q
```

and the frontend test/build commands defined in `package.json`, for example:

```bash
npm test
npm run build
```

Use actual script names if they differ. Fix all actionable failures before finishing.

---

## 13. Documentation and GitHub readiness

### 13.1 README.md

Write a professional, accurate README containing:

1. Project title and concise description.
2. A clear “local processing / privacy” statement, accurately describing the network behavior.
3. Main features.
4. Screenshots section with placeholders only until genuine screenshots are captured.
5. Supported conversion table linked to `docs/CONVERSION_SUPPORT.md`.
6. Architecture overview.
7. Prerequisites and optional system dependencies.
8. Windows installation instructions.
9. Run instructions.
10. Build/test instructions.
11. Examples of common conversions.
12. Configuration and storage locations.
13. Troubleshooting.
14. Security notes and limitations.
15. Third-party licenses.
16. Contribution guidance.
17. MIT license reference.

Do not claim “supports every format” or “100% private” without a precise explanation. State that processing is local and that the app does not intentionally transmit files externally; explain that local network exposure is disabled by default.

### 13.2 LICENSE

Add the standard MIT License with the correct year and project copyright holder left generic if the user has not supplied one. Do not invent the user's legal name or organization.

### 13.3 .gitignore

At minimum ignore:

```gitignore
# Python
__pycache__/
*.py[cod]
.venv/
venv/
.pytest_cache/
.mypy_cache/
.ruff_cache/

# Node
node_modules/
frontend/node_modules/
frontend/dist/

# Local configuration and secrets
.env
.env.*.local
!.env.example

# Runtime files and user data
data/
temp/
*.sqlite
*.sqlite3
*.db
logs/
*.log
uploads/
outputs/

# OS/editor
.DS_Store
Thumbs.db
.vscode/
.idea/
```

Adjust only when a file is intentionally part of the project. Do not ignore required lockfiles.

### 13.4 GitHub release hygiene

Before declaring the repository ready:

- Run `git status` and inspect staged and unstaged changes.
- Confirm no API keys, passwords, personal files, temporary outputs, local databases, or secrets are included.
- Include dependency lockfiles where appropriate for reproducible setup.
- Ensure screenshot placeholders are not misrepresented as real screenshots.
- Ensure README support claims match the capability registry and tests.
- Do not push to GitHub unless the user explicitly asks and the agent has authorized GitHub access. Prepare the repository locally otherwise.

---

## 14. Development milestones and required deliverables

Implement sequentially. Each milestone must leave the repository in a working state.

### Milestone 0 — Workspace inspection

Deliverables:
- Existing directory inspected.
- Git state recorded.
- `docs/WORKSPACE_ASSESSMENT.md` created.
- Risk-aware implementation plan.

Exit criteria: No existing user work was overwritten or deleted.

### Milestone 1 — Foundation

Implement:
- Backend application and health endpoint.
- Frontend shell and local API connection.
- Configuration system.
- Logging and typed error responses.
- Windows setup/run scripts.
- Dependency checker skeleton.

Exit criteria: App starts locally and health check works.

### Milestone 2 — Registry and file intake

Implement:
- Conversion base interface.
- Registry and capability detection.
- Format API.
- Safe upload handling and file detection.
- Job/item models and state machine.

Exit criteria: UI accurately displays detected inputs and compatible outputs from backend registry.

### Milestone 3 — Images and PDF

Implement common Pillow routes and PDF text/page image routes. Add optional PDF-to-DOCX only if tested.

Exit criteria: Every enabled route has integration validation and error handling.

### Milestone 4 — Documents, spreadsheets, and presentations

Implement tested Pandoc/LibreOffice/OpenPyXL/Pandas routes, including multi-sheet behavior.

Exit criteria: Office tool absence is handled gracefully; outputs are validated.

### Milestone 5 — Audio and video

Implement FFmpeg routes based on actual encoders and decoders.

Exit criteria: ffprobe validates outputs; progress/cancellation/timeouts work to the extent supported.

### Milestone 6 — Archives

Implement ZIP/TAR/GZ and optional 7Z with strict extraction/repacking safety limits.

Exit criteria: security tests cover path traversal and resource limits.

### Milestone 7 — Complete UI and persistence

Implement batch queue, progress, downloads, ZIP download-all, history, themes, settings, optional preview, and cleanup.

Exit criteria: all controls have real behavior; partial batch success works.

### Milestone 8 — Hardening and release preparation

Run complete tests, fix regressions, review security, verify docs, update format support matrix, and prepare GitHub-ready repository.

Exit criteria: acceptance checklist below is satisfied or every unmet item is explicitly documented.

---

## 15. Definition of done / final acceptance checklist

The project is complete only when the following have been verified:

### Application

- [ ] The workspace was inspected before modifications.
- [ ] The app starts using documented commands/scripts on Windows.
- [ ] Frontend and backend communicate successfully on localhost.
- [ ] App remains usable without an internet connection after dependencies are installed.
- [ ] Backend binds to loopback by default.
- [ ] App does not include analytics, telemetry, authentication, payment, cloud storage, or SaaS functionality.

### Conversion behavior

- [ ] Input type is detected and displayed.
- [ ] Only implemented, enabled, tested conversions appear.
- [ ] Unsupported conversions produce a useful explanation.
- [ ] Originals remain unchanged.
- [ ] Multiple files can be processed in one batch.
- [ ] One failed item does not discard successful items.
- [ ] Output files are validated before completion is reported.
- [ ] Download one and download-all work.
- [ ] Quality/settings are validated on the backend.
- [ ] Conversion progress is genuine or honestly indeterminate.

### Reliability and safety

- [ ] File size and batch limits are enforced.
- [ ] Dangerous filenames and path traversal are blocked.
- [ ] Archive extraction limits and traversal tests pass.
- [ ] Subprocesses use argument arrays and timeouts.
- [ ] Cancellation and cleanup are safe.
- [ ] No arbitrary client path can be downloaded or deleted.
- [ ] Local history stores metadata, not file content.
- [ ] Temporary files are cleaned according to documented policy.

### UX

- [ ] Drag-and-drop and Browse work.
- [ ] Light, dark, and system theme work (or the documented selected theme scope is complete).
- [ ] History persists after app restart.
- [ ] All buttons and controls work.
- [ ] Empty, loading, error, success, unsupported, and partial-success states are implemented.
- [ ] UI is keyboard-accessible and responsive.

### Quality and release

- [ ] Backend tests executed and results documented.
- [ ] Frontend tests/build executed and results documented.
- [ ] Every advertised conversion has a test or is clearly marked experimental and hidden from normal supported routes.
- [ ] README, MIT License, `.gitignore`, and dependency documentation exist.
- [ ] No personal or temporary files are committed.
- [ ] Known limitations are clearly documented.

---

## 16. Final report required from the AI agent

When implementation is finished, provide a concise but complete report containing:

1. What was found during workspace inspection.
2. What was built and the final architecture.
3. Exact commands to install prerequisites and run the application on Windows.
4. Where data, history, temporary files, and outputs are stored.
5. Which conversion pairs are genuinely enabled and tested on this machine.
6. Which formats are unavailable and exactly which optional dependency enables them.
7. Test commands and real pass/fail/skip counts.
8. Known limitations and any incomplete acceptance criteria.
9. How to add a new conversion route (registry, converter, validation, tests, docs, capability response).
10. How to prepare and push the repository to GitHub, without pushing unless explicitly authorized.

Do not end with a claim that the project is “fully functional” if any core flow is broken or if the advertised conversion routes have not been validated.

---

## 17. How to add a new conversion format later

Every new route should follow this checklist:

1. Confirm the intended input/output pair and choose the appropriate open-source conversion library/tool.
2. Verify the tool supports the exact input and output formats on the target OS.
3. Add the converter implementation in the correct `converters/` module.
4. Use the common converter interface and typed options schema.
5. Add an explicit route to the central registry with dependencies and limitation notes.
6. Add or update dependency detection so the route is enabled only when its requirements are available.
7. Add safe input validation, output naming, and format-specific output validation.
8. Add a small synthetic integration fixture and test the actual conversion.
9. Add error cases and security/resource-limit tests where relevant.
10. Update `docs/CONVERSION_SUPPORT.md` and dependency documentation.
11. Confirm `/api/formats` exposes the route and the frontend shows it without hardcoded changes.
12. Run backend tests, frontend tests/build, and a manual smoke test.
13. Update README support claims only after the route passes.

A new route is not complete until the registry, runtime capability reporting, tests, and documentation agree.

---

# End of specification
