"""Filename, path, and request guards. Client paths are never trusted."""

from __future__ import annotations

import re
from pathlib import Path

from converters.base import UnsafePath

RESERVED_WINDOWS = {
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9",
}

DENY_EXTENSIONS = {
    "exe", "bat", "cmd", "com", "msi", "scr", "ps1", "dll", "js", "vbs", "hta",
    "apk", "jar", "lnk", "sys", "cpl",
}


class SecurityError(Exception):
    def __init__(self, code: str, message: str, details: str = ""):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details


def extension_of(name: str) -> str:
    cleaned = name.replace("\\", "/").split("/")[-1]
    if cleaned.lower().endswith(".tar.gz"):
        return "tgz"
    suffix = Path(cleaned).suffix.lower().lstrip(".")
    aliases = {
        "jpeg": "jpg",
        "tif": "tiff",
        "htm": "html",
        "markdown": "md",
        "tgz": "tgz",
    }
    return aliases.get(suffix, suffix)


def safe_display_name(name: str | None) -> str:
    raw = (name or "file").replace("\\", "/").split("/")[-1]
    raw = raw.replace("\x00", "")
    raw = re.sub(r"[^A-Za-z0-9._ -]", "_", raw).strip(" .")
    if not raw or raw in {".", ".."}:
        raw = "file"
    stem = Path(raw).stem
    if stem.upper() in RESERVED_WINDOWS:
        raw = f"file_{raw}"
    return raw[:120]


def safe_stem(name: str | None) -> str:
    display = safe_display_name(name)
    if display.lower().endswith(".tar.gz"):
        stem = display[:-7]
    else:
        stem = Path(display).stem
    stem = re.sub(r"[^A-Za-z0-9._ -]", "_", stem).strip(" .")
    if not stem or stem.upper() in RESERVED_WINDOWS:
        stem = "file"
    return stem[:80]


def resolve_under(root: Path, candidate: Path) -> Path:
    text = str(candidate)
    if "\x00" in text or text.startswith("\\\\") or text.startswith("//"):
        raise UnsafePath()
    root_resolved = root.resolve()
    if candidate.is_absolute():
        target = candidate
    else:
        target = root_resolved / candidate
    resolved = target.resolve()
    try:
        resolved.relative_to(root_resolved)
    except ValueError as exc:
        raise UnsafePath() from exc
    if resolved == root_resolved:
        raise UnsafePath()
    return resolved


def assert_member_name(name: str) -> str:
    if not name or "\x00" in name:
        raise UnsafePath()
    normalized = name.replace("\\", "/")
    if normalized.startswith("/") or normalized.startswith("//"):
        raise UnsafePath()
    if re.match(r"^[A-Za-z]:", normalized):
        raise UnsafePath()
    parts = [part for part in normalized.split("/") if part not in {"", "."}]
    if not parts or any(part == ".." for part in parts):
        raise UnsafePath()
    if any(len(part) > 180 for part in parts):
        raise UnsafePath()
    safe_parts = []
    for part in parts:
        cleaned = re.sub(r"[^A-Za-z0-9._ -]", "_", part).strip(" .")
        if not cleaned or cleaned.upper() in RESERVED_WINDOWS:
            cleaned = "entry"
        safe_parts.append(cleaned[:80])
    return "/".join(safe_parts)


def hostname_from_header(value: str) -> str:
    value = (value or "").strip().lower()
    if value.startswith("["):
        end = value.find("]")
        return value[1:end] if end > 1 else ""
    if value.count(":") == 1:
        return value.split(":", 1)[0]
    return value
