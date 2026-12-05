# Workspace assessment

Inspection date: 2026-12-05. No files were deleted or overwritten during inspection.

## Existing structure

The workspace `c:\Users\Chauhan\OneDrive\Desktop\Projects\File Converter` contained a single file:

- `UNIVERSAL_FILE_CONVERTER_BUILD_SPEC.md` (implementation contract)

There was no source tree, no dependency manifest, no tests, and no existing application to migrate. The specification file is preserved unchanged.

## Git state

- Not a Git repository at inspection time (`git status` failed with “not a git repository”).
- No branch, commits, remotes, or uncommitted history.
- Git will be initialized locally so the project can be reviewed. Nothing will be pushed unless explicitly authorized.

## Detected technologies

| Tool | Result |
|---|---|
| Python | 3.14.6 at `C:\Program Files\Python314\python.exe` (only interpreter found) |
| Node.js | v26.3.1 |
| npm | 11.16.0 |
| FFmpeg / ffprobe | Not on PATH |
| LibreOffice (`soffice`) | Not found |
| Pandoc | Not on PATH |
| 7-Zip | Not on PATH |

Python 3.14 is newer than the 3.11 baseline in the spec. The implementation targets this interpreter and records any package that cannot be installed.

## Reusable components

None. The spec is the only artifact. The target layout in spec section 2 is created at the workspace root (not nested in an extra `universal-file-converter/` folder) so the existing spec stays beside the app.

## Risks

- Audio, video, LibreOffice office/presentation routes, and Pandoc routes cannot be integration-tested here. Those routes stay disabled in `/api/formats` until the required executable is installed. They are not advertised as working.
- Optional native libraries (Cairo for SVG, libheif for HEIC) are not assumed. Those inputs stay hidden.
- Pillow, PyMuPDF, Pandas, and OpenPyXL must import successfully on Python 3.14 or the related routes stay disabled.
- OneDrive may lock files under the project path. Runtime data defaults to `%LOCALAPPDATA%\UniversalFileConverter`, not the repository.
- Binding, CORS, and CSRF must stay loopback-only. Tests must not open a browser.

## Implementation plan

1. Foundation: FastAPI on `127.0.0.1`, typed settings, sanitized errors, Vite React shell, Windows setup/run scripts, dependency checker.
2. Central conversion registry, capability detection, signature-based detection, safe uploads, job state machine.
3. Pillow image routes and PyMuPDF PDF routes, each validated by reopening outputs.
4. Pure-Python document and spreadsheet routes (UTF-8 text, HTML text extraction, python-docx, OpenPyXL/Pandas). Pandoc and LibreOffice adapters are implemented but enabled only when the executable is detected.
5. FFmpeg audio/video adapters with encoder checks, timeouts, and cancellation. Hidden while FFmpeg is absent.
6. ZIP, TAR, and gzip routes with traversal and archive-bomb limits. 7Z only if `py7zr` imports.
7. Batch queue, real stage or indeterminate progress, downloads, ZIP download-all, SQLite metadata history, themes, settings, cleanup.
8. Unit, integration, and security tests; frontend tests and production build; documentation that matches the routes actually enabled on this machine.

Defaults chosen without further questions: JavaScript (not TypeScript) with JSDoc-style modules, a small original CSS design system, SQLite metadata only, in-process thread pool (no Redis/Celery), and per-launch CSRF header plus Host/Origin checks.
