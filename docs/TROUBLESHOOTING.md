# Troubleshooting

## 1. "Local conversion backend is unreachable" in the browser
- Make sure you launched the app via `.\scripts\run_windows.ps1` (or `.\scripts\run_windows.ps1 -Dev` if running Vite separately).
- Confirm nothing else is occupying port `8765` (or pass `-Port 8766` to `run_windows.ps1`).

## 2. Audio, Video, Office, or Pandoc formats are not listed
- Universal File Converter hides routes whose tools are not detected on the machine.
- Run `.\.venv\Scripts\python.exe scripts\check_dependencies.py` to see what is missing.
- Install the optional tool (FFmpeg, LibreOffice, or Pandoc), add it to Windows `PATH`, or set `UFC_FFMPEG_PATH`, `UFC_FFPROBE_PATH`, `UFC_LIBREOFFICE_PATH`, or `UFC_PANDOC_PATH` in `.env`, then click **Capabilities -> Refresh** in the app.

## 3. OneDrive file locks or slow syncing
- Runtime temporary files, SQLite history, and converted outputs are stored in `%LOCALAPPDATA%\UniversalFileConverter` by default—not inside the OneDrive repository folder—specifically to avoid OneDrive file-locking conflicts.

## 4. Encrypted PDF errors
- Password-protected PDFs fail with `ENCRYPTED_PDF` unless you open **Settings** on the PDF item card and enter the PDF password. Passwords are never saved to history or logs.

## 5. Cleaning up retained outputs manually
- Converted outputs auto-expire after `output_retention_hours` (24 hours by default). To purge immediately, run:
  ```powershell
  .\.venv\Scripts\python.exe scripts\clean_temp.py --all
  ```
