"""Dependency and capability checker for Universal File Converter."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.core.config import get_settings
from converters.capabilities import detect_capabilities
from converters.registry import enabled_routes

CORE_PYTHON_PACKAGES = ("pillow", "pymupdf", "openpyxl", "pandas", "python_docx", "markdown", "defusedxml")
OPTIONAL_TOOLS = ("py7zr", "cairosvg", "pillow_heif", "ffmpeg", "ffprobe", "libreoffice", "pandoc", "seven_zip")


def main() -> int:
    as_json = "--json" in sys.argv
    settings = get_settings()
    snapshot = detect_capabilities(settings)
    routes = enabled_routes(snapshot)
    tools = snapshot.get("tools", {})

    missing_required = [name for name in CORE_PYTHON_PACKAGES if not tools.get(name, {}).get("available")]
    missing_optional = [name for name in OPTIONAL_TOOLS if not tools.get(name, {}).get("available")]

    if as_json:
        print(
            json.dumps(
                {
                    "tools": tools,
                    "enabled_routes": len(routes),
                    "missing_required": missing_required,
                    "missing_optional": missing_optional,
                },
                indent=2,
            )
        )
    else:
        print("Universal File Converter — Dependency Check")
        print("=" * 45)
        for name in (*CORE_PYTHON_PACKAGES, *OPTIONAL_TOOLS):
            info = tools.get(name, {})
            status = "OK" if info.get("available") else "MISSING"
            kind = "required" if name in CORE_PYTHON_PACKAGES else "optional"
            version = f" ({info['version']})" if info.get("version") else ""
            print(f"[{status:7}] {name:14} [{kind:8}]{version}")
            if not info.get("available") and info.get("detail"):
                print(f"          -> {info['detail']}")
        print("-" * 45)
        print(f"Enabled conversion routes on this machine: {len(routes)}")
        if missing_required:
            print("Result: Missing required Python packages. Run: pip install -r requirements.txt")
        elif missing_optional:
            print("Result: Core converter ready; some optional CLI/format tools are absent.")
        else:
            print("Result: All required and optional dependencies detected.")

    if missing_required:
        return 2
    if missing_optional:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
