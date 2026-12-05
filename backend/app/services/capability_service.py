"""Cached runtime capability detection."""

from __future__ import annotations

import threading
import time

from backend.app.core.config import Settings
from converters.capabilities import detect_capabilities


class CapabilityService:
    def __init__(self, settings: Settings, ttl_sec: float = 60.0) -> None:
        self._settings = settings
        self._ttl_sec = ttl_sec
        self._lock = threading.Lock()
        self._cached: dict | None = None
        self._cached_at: float = 0.0

    def get(self, refresh: bool = False) -> dict:
        with self._lock:
            now = time.monotonic()
            if refresh or self._cached is None or (now - self._cached_at) > self._ttl_sec:
                snapshot = detect_capabilities(self._settings)
                snapshot["warnings"] = _build_warnings(snapshot)
                snapshot["checked_at"] = time.time()
                self._cached = snapshot
                self._cached_at = now
            return self._cached


def _build_warnings(snapshot: dict) -> list[str]:
    tools = snapshot.get("tools", {})
    warnings: list[str] = []
    for key in ("ffmpeg", "ffprobe", "libreoffice", "pandoc"):
        info = tools.get(key, {})
        if not info.get("available") and info.get("detail"):
            warnings.append(info["detail"])
    return warnings
