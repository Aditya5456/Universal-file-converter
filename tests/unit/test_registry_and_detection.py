"""Unit tests for registry, capability filtering, detection, security helpers, and cleanup."""

from __future__ import annotations

import gzip
import io
import os
import tarfile
import time
import zipfile
from pathlib import Path

import pytest
from PIL import Image

from backend.app.core.config import Settings
from backend.app.core.logging import RedactFilter
from backend.app.core.security import SecurityError, assert_member_name, resolve_under, safe_display_name, safe_stem
from backend.app.services.cleanup_service import cleanup_expired_jobs, safe_rmtree
from backend.app.services.detection_service import detect_file_type
from backend.app.services.history_service import HistoryService
from converters.base import ConverterError, OptionField, UnsafePath, apply_options
from converters.capabilities import detect_capabilities
from converters.registry import all_routes, enabled_routes, find_route, public_route_catalog


def test_registry_filtering_hides_missing_tools() -> None:
    empty_snapshot = {"tools": {}, "encoders": [], "decoders": []}
    empty_routes = enabled_routes(empty_snapshot)
    assert all(route.required_tools == () for route in empty_routes)
    assert find_route("mp4", "webm", empty_snapshot) is None
    assert find_route("png", "jpg", empty_snapshot) is None

    pillow_only = {
        "tools": {"pillow": {"available": True}, "pymupdf": {"available": False}},
        "encoders": [],
        "decoders": [],
    }
    routes = enabled_routes(pillow_only)
    assert any(r.id == "image.png.jpg" for r in routes)
    assert not any(r.id == "pdf.pdf.png" for r in routes)
    assert find_route("png", "zip", pillow_only).id == "archive.any.zip"

    catalog = public_route_catalog(pillow_only)
    assert catalog["unavailable_count"] > 0
    assert any(cat["id"] == "image" for cat in catalog["categories"])


def test_detection_service_signatures_and_rejections(tmp_path: Path) -> None:
    png_path = tmp_path / "img.bin"
    Image.new("RGB", (4, 4), (255, 0, 0)).save(png_path, format="PNG")
    det = detect_file_type(png_path, "renamed.jpg")
    assert det.format == "png"

    exe_path = tmp_path / "prog.png"
    exe_path.write_bytes(b"MZ\x90\x00" + b"\x00" * 32)
    with pytest.raises(SecurityError):
        detect_file_type(exe_path, "prog.png")

    with pytest.raises(SecurityError):
        detect_file_type(png_path, "not_a_text.txt")

    gz_path = tmp_path / "sample.gz"
    with gzip.open(gz_path, "wb") as handle:
        handle.write(b"hello gzip")
    assert detect_file_type(gz_path, "sample.gz").format == "gz"

    tgz_path = tmp_path / "bundle.tar.gz"
    inner = tmp_path / "a.txt"
    inner.write_text("hi", encoding="utf-8")
    with tarfile.open(tgz_path, "w:gz") as archive:
        archive.add(inner, arcname="a.txt")
    assert detect_file_type(tgz_path, "bundle.tar.gz").format == "tgz"

    zip_path = tmp_path / "pack.zip"
    with zipfile.ZipFile(zip_path, "w") as archive:
        archive.writestr("a.txt", "hello")
    assert detect_file_type(zip_path, "pack.zip").format == "zip"

    txt_path = tmp_path / "notes.md"
    txt_path.write_text("# Heading\nBody", encoding="utf-8")
    assert detect_file_type(txt_path, "notes.md").format == "md"


def test_security_filename_and_path_helpers(tmp_path: Path) -> None:
    assert safe_display_name(r"..\..\CON.txt").startswith("file_")
    assert safe_stem("archive.tar.gz") == "archive"
    assert assert_member_name("dir/sub/file.txt") == "dir/sub/file.txt"

    for bad in ("../secret.txt", "/etc/passwd", r"C:\Windows\win.ini", r"\\server\share\a", "a\x00b"):
        with pytest.raises(UnsafePath):
            assert_member_name(bad)

    with pytest.raises(UnsafePath):
        resolve_under(tmp_path, Path("../outside"))
    with pytest.raises(UnsafePath):
        resolve_under(tmp_path, tmp_path)


def test_option_validation_and_reject_client_paths() -> None:
    field = OptionField("quality", "integer", "Quality", 85, 1, 100)
    assert field.validate(90) == 90
    with pytest.raises(ConverterError):
        field.validate(101)
    with pytest.raises(ConverterError):
        field.validate(True)

    route = next(r for r in all_routes() if r.id == "image.png.jpg")
    with pytest.raises(ConverterError):
        apply_options(route, {"output_path": "/tmp/evil"})
    with pytest.raises(ConverterError):
        apply_options(route, {"unknown_key": 1})


def test_cleanup_service_stays_under_root_and_purges_expired(tmp_path: Path) -> None:
    root = tmp_path / "jobs"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    assert safe_rmtree(root, outside) is False
    assert outside.exists()

    old_job = root / "oldjob"
    old_job.mkdir()
    (old_job / "out.txt").write_text("old", encoding="utf-8")
    stale_ts = time.time() - 7200
    os.utime(old_job, (stale_ts, stale_ts))

    fresh_job = root / "freshjob"
    fresh_job.mkdir()
    (fresh_job / "out.txt").write_text("fresh", encoding="utf-8")

    history = HistoryService(tmp_path / "db" / "history.sqlite3")
    history.record(
        {
            "id": "i1",
            "job_id": "oldjob",
            "item_id": "i1",
            "display_name": "a.txt",
            "input_format": "txt",
            "output_format": "html",
            "status": "completed",
            "input_bytes": 1,
            "output_bytes": 10,
            "duration_ms": 5,
            "output_filename": "a.html",
            "output_available": True,
        }
    )

    removed = cleanup_expired_jobs(root, retention_hours=1, history_service=history)
    assert removed == 1
    assert not old_job.exists()
    assert fresh_job.exists()
    assert history.get("i1")["output_available"] == 0


def test_logging_redacts_passwords() -> None:
    import logging

    flt = RedactFilter()
    rec = logging.LogRecord("ufc", logging.INFO, "", 1, "pdf password=supersecret", (), None)
    assert flt.filter(rec) is True
    assert "supersecret" not in rec.getMessage()


def test_capabilities_snapshot_has_expected_structure() -> None:
    snap = detect_capabilities(Settings())
    assert "tools" in snap
    assert snap["tools"]["pillow"]["available"] is True


def test_origin_list_includes_the_configured_runtime_port() -> None:
    settings = Settings(port=18765)

    origins = settings.origin_list()

    assert "http://127.0.0.1:18765" in origins
    assert "http://localhost:18765" in origins
