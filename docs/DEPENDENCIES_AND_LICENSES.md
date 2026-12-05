# Dependencies and Licenses

Project source code written for Universal File Converter is licensed under the [MIT License](../LICENSE). Third-party Python packages, frontend packages, and optional external CLI tools retain their own licenses listed below.

## Python Dependencies (`requirements.txt`)

| Package | Version | License | Purpose |
|---|---|---|---|
| `fastapi` | 0.165.2 | MIT | Local REST and WebSocket API |
| `uvicorn` | 0.55.0 | BSD-3-Clause | ASGI server |
| `pydantic` / `pydantic-settings` | 2.14.4 / 2.16.4 | MIT | Typed config & request validation |
| `python-multipart` | 0.0.34 | Apache-2.0 | Streaming multipart file upload parsing |
| `pillow` | 13.0.0 | HPND (MIT-CMU) | Raster image conversion |
| `pymupdf` | 2.2 | AGPL-3.0 (or commercial) | PDF reading, rendering, text extraction, creation |
| `openpyxl` | 3.1.5 | MIT | XLSX reading and writing |
| `pandas` | 3.1.2 | BSD-3-Clause | Delimited table parsing |
| `python-docx` | 1.2.0 | MIT | DOCX paragraph reading/writing |
| `markdown` | 3.11.4 | BSD-3-Clause | Markdown to HTML conversion |
| `defusedxml` | 0.7.1 | PSF-2.0 | Safe XML parsing support |
| `platformdirs` | 4.14.9 | MIT | OS-standard local data directory resolution |
| `py7zr` | 1.1.4 | LGPL-2.1-or-later | 7Z archive reading/writing |
| `websockets` | 17.4 | BSD-3-Clause | WebSocket transport |
| `httpx` / `pytest` | 0.29.0 / 9.2.0 | BSD-3-Clause / MIT | Test client & test runner |

*Note on PyMuPDF:* PyMuPDF is dual-licensed under AGPL-3.0 and commercial terms. Keep this in mind if redistributing binaries or offering network services.

## Frontend Dependencies (`frontend/package.json`)

| Package | License | Purpose |
|---|---|---|
| `react` / `react-dom` | MIT | UI rendering |
| `lucide-react` | ISC | UI icons |
| `vite` / `@vitejs/plugin-react` | MIT | Build tool & dev server |
| `vitest` / `@testing-library/*` / `jsdom` | MIT | Frontend unit/component tests |

## Optional External System Tools (Not Bundled)

| Tool | License | Purpose |
|---|---|---|
| FFmpeg / ffprobe | LGPL-2.1+ or GPL-2.0+ (build-dependent) | Audio & video conversion |
| LibreOffice (`soffice`) | MPL-2.0 | Legacy Office, ODF, and presentation conversion |
| Pandoc | GPL-2.0-or-later | Extended structured document conversion |
| 7-Zip | LGPL-2.1+ (with unRAR restrictions on full bundle) | Optional CLI (`py7zr` is used directly in Python) |
