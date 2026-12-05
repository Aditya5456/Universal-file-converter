"""Local user preferences stored in settings.json inside app data dir."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from backend.app.core.config import Settings

ALLOWED_THEMES = {"system", "light", "dark"}


class SettingsService:
    def __init__(self, app_settings: Settings) -> None:
        self._app_settings = app_settings
        self._path = app_settings.resolved_data_dir() / "settings.json"
        self._lock = threading.Lock()

    def _defaults(self) -> dict[str, Any]:
        return {
            "theme": "system",
            "output_retention_hours": self._app_settings.output_retention_hours,
            "default_options": {},
        }

    def get(self) -> dict[str, Any]:
        with self._lock:
            defaults = self._defaults()
            if not self._path.exists():
                return defaults
            try:
                stored = json.loads(self._path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                return defaults
            if not isinstance(stored, dict):
                return defaults
            merged = dict(defaults)
            if stored.get("theme") in ALLOWED_THEMES:
                merged["theme"] = stored["theme"]
            retention = stored.get("output_retention_hours")
            if isinstance(retention, int) and 1 <= retention <= 168:
                merged["output_retention_hours"] = retention
            if isinstance(stored.get("default_options"), dict):
                merged["default_options"] = stored["default_options"]
            return merged

    def update(self, patch: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            current = self._defaults()
            if self._path.exists():
                try:
                    existing = json.loads(self._path.read_text(encoding="utf-8"))
                    if isinstance(existing, dict):
                        current.update(existing)
                except (OSError, json.JSONDecodeError):
                    pass
            if patch.get("theme") in ALLOWED_THEMES:
                current["theme"] = patch["theme"]
            if isinstance(patch.get("output_retention_hours"), int) and 1 <= patch["output_retention_hours"] <= 168:
                current["output_retention_hours"] = patch["output_retention_hours"]
            if isinstance(patch.get("default_options"), dict):
                current["default_options"] = patch["default_options"]
            self._path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._path.with_suffix(".tmp")
            tmp.write_text(json.dumps(current, indent=2), encoding="utf-8")
            tmp.replace(self._path)
            return current
