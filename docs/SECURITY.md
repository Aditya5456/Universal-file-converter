# Security Design

## Network & Origin Isolation

- **Loopback only:** `Settings.host` validates that the server binds only to `127.0.0.1`, `localhost`, or `::1`.
- **Host & Origin validation:** Every HTTP request and WebSocket upgrade rejects non-loopback `Host` headers and disallowed `Origin` headers.
- **CORS:** Restricted to explicit local origins (`127.0.0.1` / `localhost` on ports `5173` and `8765`), with `allow_credentials=False`.
- **CSRF protection:** A per-launch random token (`app.state.csrf_token`) is required in `X-UFC-CSRF` for all state-changing `/api/` requests (`POST`, `PUT`, `PATCH`, `DELETE`).
- **Response headers:** All responses carry `X-Content-Type-Options: nosniff` and `Referrer-Policy: no-referrer`. Inline previews additionally enforce `Content-Security-Policy: default-src 'none'; sandbox`.

## Filesystem & Path Safety

- Client filenames are sanitized solely for display (`safe_display_name`, `safe_stem`), handling Windows reserved device names (`CON`, `NUL`, `COM1`, etc.).
- Internal storage uses random UUID/hex IDs under `%LOCALAPPDATA%\UniversalFileConverter\jobs`.
- All path resolutions and deletions pass through `resolve_under()` and `safe_rmtree()` so operations cannot escape the app-owned root.
- Client options containing `path` or `dir` keys are rejected in `apply_options()`.

## Untrusted Input & Resource Controls

- **Content-first detection:** `detect_file_type()` inspects magic bytes, ZIP/OLE2/EBML headers, and UTF-8 validity rather than trusting extensions. Executables (`exe`, `dll`, `bat`, `ps1`, `js`, `MZ`/`ELF`) are rejected.
- **Upload & conversion limits:** Configurable limits on per-file bytes (100 MB), batch bytes (200 MB), batch file count (20), image pixels (40M), PDF pages (50), PDF DPI (200), archive entries (200), expanded archive bytes (200 MB), and archive compression ratio (100x).
- **Archive safety:** Rejects traversal (`..`), drive prefixes, UNC paths, symlinks/hardlinks/device nodes, and colliding sanitized entry names across ZIP, TAR, TGZ, and 7Z (including streaming byte caps for `py7zr`).
- **Spreadsheet safety:** Formula-like cell values starting with `=`, `+`, `-`, `@`, `\t`, or `\r` are prefixed with `'` by default (`safe_csv=True`).
- **HTML & Markdown safety:** Markdown expanding to `<script` is rejected; text-to-HTML escapes all text.
- **Metadata & logging privacy:** Image EXIF metadata (including GPS) is stripped by default; PDF passwords and sensitive fields are redacted in logs and never persisted.

## Subprocess Safety

- External converters (`ffmpeg`, `ffprobe`, `soffice`, `pandoc`) are invoked exclusively via argument lists with `shell=False`, explicit timeouts, and process-tree termination on cancellation (`taskkill /F /T` on Windows).
- LibreOffice runs with an isolated temporary user profile per job, and Pandoc runs with `--sandbox`.
