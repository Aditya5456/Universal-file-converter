# Conversion Support Matrix

This document reflects the exact routes registered in `converters/registry.py` (178 total routes). Runtime availability in `/api/formats` depends on installed libraries and executables detected by `converters/capabilities.py`.

**Current development environment status** (Python 3.14.6): **83 routes enabled**, **95 routes disabled** due to missing optional system executables (`ffmpeg`, `ffprobe`, `soffice`, `pandoc`).

## Summary by Category

| Category | Total Routes | Enabled Here | Dependencies | Notes / Limitations |
|---|---:|---:|---|---|
| Image (`image_converter.py`) | 44 | 44 | `pillow` | `png`, `jpg`, `webp`, `bmp`, `tiff`, `gif`, `ico` (includes `jpg`/`webp` recompression). Multi-frame GIF/TIFF exports ZIPs when targeting single-frame formats. EXIF stripped by default. SVG (`cairosvg`) and HEIC (`pillow-heif`) are not registered/enabled without native libs. |
| PDF (`pdf_converter.py`) | 11 | 11 | `pymupdf`, `pillow` | `pdf -> txt|png|jpg`, `txt -> pdf`, and 7 `<image> -> pdf` routes. Multi-page PNG/JPG renders pack into ZIP. Encrypted PDFs require user password. No OCR on scanned PDFs. |
| Document — Pure Python (`document_converter.py`) | 8 | 8 | `python_docx`, `markdown`, stdlib | `txt -> md|html|docx`, `md -> txt|html`, `html -> txt`, `docx -> txt|html`. Paragraph-level conversion; scripts are rejected/stripped. |
| Document — Pandoc (`document_converter.py`) | 15 | 0 | `pandoc` (optional CLI) | `md -> docx|odt|rtf|epub`, `html -> md|docx`, `docx -> md|odt|epub`, `odt -> docx|md`, `rtf -> docx|txt`, `epub -> txt|html`. Runs with `--sandbox`. |
| Document — LibreOffice (`document_converter.py`) | 8 | 0 | `libreoffice` (optional CLI) | `doc -> docx|pdf|txt|odt`, `docx -> pdf|odt`, `odt -> pdf`, `rtf -> pdf`. Uses isolated user profile per job. |
| Spreadsheet — Pure Python (`spreadsheet_converter.py`) | 6 | 6 | `openpyxl`, `pandas` | `csv <-> tsv`, `csv|tsv -> xlsx`, `xlsx -> csv|tsv`. Multi-sheet XLSX exports as ZIP unless one sheet is chosen. Formula-like cells neutralized by default. Legacy `.xls` is not handled by OpenPyXL. |
| Spreadsheet — LibreOffice (`spreadsheet_converter.py`) | 6 | 0 | `libreoffice` (optional CLI) | `xls -> xlsx|csv`, `ods -> xlsx|csv`, `xlsx -> ods|pdf`. |
| Presentation (`presentation_converter.py`) | 6 | 0 | `libreoffice` (optional CLI) | `ppt -> pdf|pptx`, `pptx -> pdf|odp`, `odp -> pdf|pptx`. |
| Audio (`media_converter.py`) | 30 | 0 | `ffmpeg`, `ffprobe` + encoders/decoders | All pairs across `mp3`, `wav`, `flac`, `ogg`, `aac`, `m4a`. Upsampling rejected; trim uses duration. |
| Video (`media_converter.py`) | 30 | 0 | `ffmpeg`, `ffprobe` + encoders/decoders | All pairs across `mp4`, `avi`, `mov`, `mkv`, `webm`, `wmv`. No upscaling; audio kept when supported. |
| Archive (`archive_converter.py`) | 14 | 14 | stdlib + `py7zr` (for `7z`) | Repacks across `zip`, `tar`, `tgz`, `7z` (11 routes, `7z` requires `py7zr`), plus `any -> zip`, `any -> gz`, and `gz -> bin`. Traversal, symlinks, and bomb thresholds are enforced. |
