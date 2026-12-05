"""Runtime detection of Python packages and local converter executables."""

from __future__ import annotations

import importlib
import re
import shutil
import subprocess
from pathlib import Path


TOOL_BLOCKERS = {
    "pillow": "Pillow is not installed in the app environment.",
    "pymupdf": "PyMuPDF is not installed in the app environment.",
    "openpyxl": "OpenPyXL is not installed in the app environment.",
    "pandas": "Pandas is not installed in the app environment.",
    "python_docx": "python-docx is not installed in the app environment.",
    "markdown": "The Markdown package is not installed in the app environment.",
    "py7zr": "py7zr is not installed, so 7z conversions are unavailable.",
    "cairosvg": "Install CairoSVG and the native Cairo library to enable SVG rasterization.",
    "pillow_heif": "Install pillow-heif to enable HEIC input.",
    "ffmpeg": "Install FFmpeg and add it to PATH, or set UFC_FFMPEG_PATH.",
    "ffprobe": "Install ffprobe (it ships with FFmpeg) or set UFC_FFPROBE_PATH.",
    "libreoffice": "Install LibreOffice and set UFC_LIBREOFFICE_PATH if soffice is not on PATH.",
    "pandoc": "Install Pandoc and add it to PATH, or set UFC_PANDOC_PATH.",
}


def _version_line(args: list[str]) -> str:
    try:
        completed = subprocess.run(
            args,
            capture_output=True,
            timeout=8,
            shell=False,
            check=False,
            stdin=subprocess.DEVNULL,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    text = (completed.stdout or completed.stderr or b"").decode("utf-8", "replace")
    line = text.splitlines()[0].strip() if text.splitlines() else ""
    return line[:180]


def _which(explicit: str, names: list[str]) -> str:
    if explicit:
        path = Path(explicit)
        return str(path) if path.exists() else ""
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    return ""


def _package(name: str, import_name: str | None = None) -> dict:
    module_name = import_name or name
    try:
        module = importlib.import_module(module_name)
        version = str(getattr(module, "__version__", "installed"))
        return {"available": True, "version": version[:80], "detail": ""}
    except Exception:
        return {"available": False, "version": "", "detail": TOOL_BLOCKERS.get(name, "Not installed.")}


def _codec_set(executable: str, flag: str) -> set[str]:
    if not executable:
        return set()
    try:
        completed = subprocess.run(
            [executable, flag],
            capture_output=True,
            timeout=12,
            shell=False,
            check=False,
            stdin=subprocess.DEVNULL,
        )
    except (OSError, subprocess.TimeoutExpired):
        return set()
    names: set[str] = set()
    text = (completed.stdout or b"").decode("utf-8", "replace")
    for line in text.splitlines():
        match = re.match(r"^\s*[VAS]\S{5}\s+(\S+)", line)
        if match:
            names.add(match.group(1))
    return names


def detect_capabilities(settings) -> dict:
    ffmpeg = _which(getattr(settings, "ffmpeg_path", ""), ["ffmpeg"])
    ffprobe = _which(getattr(settings, "ffprobe_path", ""), ["ffprobe"])
    libre = _which(getattr(settings, "libreoffice_path", ""), ["soffice", "libreoffice"])
    pandoc = _which(getattr(settings, "pandoc_path", ""), ["pandoc"])
    seven = _which(getattr(settings, "seven_zip_path", ""), ["7z", "7zz"])
    encoders = _codec_set(ffmpeg, "-encoders")
    decoders = _codec_set(ffmpeg, "-decoders")
    tools = {
        "pillow": _package("pillow", "PIL"),
        "pymupdf": _package("pymupdf"),
        "openpyxl": _package("openpyxl"),
        "pandas": _package("pandas"),
        "python_docx": _package("python_docx", "docx"),
        "markdown": _package("markdown"),
        "py7zr": _package("py7zr"),
        "cairosvg": _package("cairosvg"),
        "pillow_heif": _package("pillow_heif", "pillow_heif"),
        "defusedxml": _package("defusedxml"),
        "ffmpeg": {
            "available": bool(ffmpeg),
            "version": _version_line([ffmpeg, "-version"]) if ffmpeg else "",
            "detail": "" if ffmpeg else TOOL_BLOCKERS["ffmpeg"],
            "path_configured": bool(ffmpeg),
        },
        "ffprobe": {
            "available": bool(ffprobe),
            "version": _version_line([ffprobe, "-version"]) if ffprobe else "",
            "detail": "" if ffprobe else TOOL_BLOCKERS["ffprobe"],
            "path_configured": bool(ffprobe),
        },
        "libreoffice": {
            "available": bool(libre),
            "version": _version_line([libre, "--version"]) if libre else "",
            "detail": "" if libre else TOOL_BLOCKERS["libreoffice"],
            "path_configured": bool(libre),
        },
        "pandoc": {
            "available": bool(pandoc),
            "version": _version_line([pandoc, "--version"]) if pandoc else "",
            "detail": "" if pandoc else TOOL_BLOCKERS["pandoc"],
            "path_configured": bool(pandoc),
        },
        "seven_zip": {
            "available": bool(seven),
            "version": _version_line([seven]) if seven else "",
            "detail": "" if seven else "7-Zip is optional. py7zr covers 7z when that package imports.",
            "path_configured": bool(seven),
        },
    }
    return {
        "tools": tools,
        "encoders": sorted(encoders),
        "decoders": sorted(decoders),
        "executables": {
            "ffmpeg": ffmpeg,
            "ffprobe": ffprobe,
            "libreoffice": libre,
            "pandoc": pandoc,
            "seven_zip": seven,
        },
    }


def tool_available(requirement: str, snapshot: dict) -> bool:
    if requirement.startswith("encoder:"):
        options = requirement.split(":", 1)[1].split("|")
        return any(name in snapshot.get("encoders", []) for name in options)
    if requirement.startswith("decoder:"):
        options = requirement.split(":", 1)[1].split("|")
        return any(name in snapshot.get("decoders", []) for name in options)
    info = snapshot.get("tools", {}).get(requirement, {})
    return bool(info.get("available"))


def missing_requirement(requirement: str, snapshot: dict) -> str:
    if tool_available(requirement, snapshot):
        return ""
    if requirement.startswith("encoder:"):
        names = requirement.split(":", 1)[1].replace("|", " or ")
        return f"This FFmpeg build does not include encoder {names}."
    if requirement.startswith("decoder:"):
        names = requirement.split(":", 1)[1].replace("|", " or ")
        return f"This FFmpeg build does not include decoder {names}."
    return TOOL_BLOCKERS.get(requirement, f"{requirement} is not available.")


def route_blocker(route, snapshot: dict) -> str:
    for requirement in route.required_tools:
        reason = missing_requirement(requirement, snapshot)
        if reason:
            return reason
    return ""
