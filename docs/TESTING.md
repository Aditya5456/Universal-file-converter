# Testing Report

Inspection & test verification date: 2026-12-05.

## Environment & Tool Versions

- **Python:** 3.14.6 (`.venv\Scripts\python.exe`)
- **Pytest:** 9.2.0
- **Node.js / npm:** v26.3.1 / 11.16.0
- **Vitest / Vite:** 3.2.7 / 6.4.6
- **Installed Python converters:** Pillow 13.0.0, PyMuPDF 2.2, OpenPyXL 3.1.5, Pandas 3.1.2, python-docx 1.2.0, Markdown 3.11.4, defusedxml 0.7.1, py7zr 1.1.4
- **Not installed on this machine:** FFmpeg, ffprobe, LibreOffice (`soffice`), Pandoc, 7-Zip CLI, CairoSVG, pillow-heif

## Commands Executed & Observed Results

### 1. Backend Test Suite

Command:
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

Result: **28 passed, 3 skipped, 0 failed** in 3.50s (`collected 31 items`):
- `tests/unit/test_converter_fixes.py`: **9 passed**
- `tests/unit/test_registry_and_detection.py`: **7 passed**
- `tests/security/test_security_controls.py`: **4 passed**
- `tests/integration/test_api_and_routes.py`: **8 passed, 3 skipped**
  - Skipped: `test_ffmpeg_routes_when_available` (FFmpeg absent), `test_libreoffice_routes_when_available` (LibreOffice absent), `test_pandoc_routes_when_available` (Pandoc absent)

*Note:* `test_media_trim_uses_duration_and_validate_media` in `tests/unit/test_converter_fixes.py` uses `unittest.mock.patch` on `_ffprobe_with_exe` and `run_command` to test FFmpeg argument construction and duration trim logic without FFmpeg installed.

### 2. Frontend Test Suite & Production Build

Commands:
```powershell
Push-Location frontend
npm test
npm run build
Pop-Location
```

Results:
- `npm test` (`vitest run`): **1 test file passed, 3 tests passed** in 2.29s (`src/App.test.jsx` using mocked `fetch` responses and an in-memory `localStorage` shim in `src/setupTests.js` for Node 26).
- `npm run build` (`vite build`): **Succeeded** in 2.03s (`dist/index.html` 0.47 kB, CSS 7.44 kB, JS 261.72 kB).

### 3. Dependency Checker

Command:
```powershell
.\.venv\Scripts\python.exe scripts\check_dependencies.py
```

Result: Exit code `1` (core Python packages OK, optional external tools missing). Reported **83 enabled conversion routes** on this machine.

## Output Validation Methods Verified

- **Images (`png`, `jpg`, `webp`, `bmp`, `tiff`, `ico`, animated `gif -> png` ZIP):** Reopened with Pillow, checked dimensions, pixel values for flattened alpha backgrounds, and ZIP entry count for multi-frame animations.
- **PDF (`txt -> pdf`, `pdf -> txt`, `pdf -> png`, `pdf -> jpg`, encrypted PDF):** Reopened with PyMuPDF (`pymupdf`), asserted extracted text (including wrapped long lines > 250 chars), page renderability, and `ENCRYPTED_PDF` rejection/unlock behavior.
- **Documents (`md -> html`, `txt -> docx`, `docx -> txt`, `md` script rejection):** Parsed DOCX with `python-docx`, inspected HTML tags, and verified `<script>` rejection.
- **Spreadsheets (`csv -> tsv`, `tsv -> csv`, `csv -> xlsx`, multi-sheet `xlsx -> csv` ZIP):** Reopened XLSX with OpenPyXL (preserving leading zeros), parsed CSV/TSV with `csv.reader`, and verified formula neutralization and sanitized sheet-name collision handling.
- **Archives (`zip -> tar`, `zip -> 7z`, `7z -> zip`, `any -> gz -> bin`):** Validated archives via `zipfile`, `tarfile`, `py7zr`, and `gzip`, and verified traversal, symlink, collision, and streaming size-limit rejections.

## Known Test Gaps

- Live execution of FFmpeg audio/video routes, LibreOffice document/spreadsheet/presentation routes, and Pandoc document routes is not covered by integration runs on this machine because those binaries are not installed. Those 95 routes remain disabled in `/api/formats`.
