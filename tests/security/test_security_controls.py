"""Security tests for Host/Origin/CSRF guards, traversal, bombs, limits, and script stripping."""

from __future__ import annotations

import io
import json
import tarfile
import time
import zipfile
from pathlib import Path

import pytest

from converters.archive_converter import safe_extract_tar, safe_extract_zip
from converters.base import ConverterError


def test_host_origin_and_csrf_guards(client) -> None:
    test_client, headers = client

    bad_host = test_client.get("/api/health", headers={"Host": "evil.example.com"})
    assert bad_host.status_code == 403
    assert bad_host.json()["error"]["code"] == "FORBIDDEN"

    bad_origin = test_client.get("/api/health", headers={"Origin": "https://evil.example"})
    assert bad_origin.status_code == 403

    missing_csrf = test_client.delete("/api/history")
    assert missing_csrf.status_code == 403
    assert missing_csrf.json()["error"]["code"] == "CSRF_INVALID"

    wrong_csrf = test_client.put("/api/settings", headers={"X-UFC-CSRF": "wrong"}, json={"theme": "dark"})
    assert wrong_csrf.status_code == 403

    ok = test_client.put("/api/settings", headers=headers, json={"theme": "dark"})
    assert ok.status_code == 200


def test_oversized_upload_and_client_path_option_rejection(client) -> None:
    test_client, headers = client

    # Exceeds conftest 2 MB limit
    big = b"A" * (2 * 1024 * 1024 + 10)
    resp = test_client.post(
        "/api/jobs",
        headers=headers,
        files=[("files", ("big.txt", big, "text/plain"))],
        data={"metadata": json.dumps({"targets": [{"file_index": 0, "output_format": "html", "options": {}}]})},
    )
    assert resp.status_code == 413
    assert resp.json()["error"]["code"] == "FILE_TOO_LARGE"

    # Client-supplied path option is rejected
    bad_opt = test_client.post(
        "/api/jobs",
        headers=headers,
        files=[("files", ("ok.txt", b"hello", "text/plain"))],
        data={"metadata": json.dumps({"targets": [{"file_index": 0, "output_format": "html", "options": {"output_path": "C:\\evil"}}]})},
    )
    assert bad_opt.status_code == 201
    job_id = bad_opt.json()["job_id"]
    job = test_client.get(f"/api/jobs/{job_id}").json()
    assert job["items"][0]["status"] == "failed"
    assert job["items"][0]["error"]["code"] == "VALIDATION"


def test_markdown_script_tag_is_rejected(client) -> None:
    test_client, headers = client
    resp = test_client.post(
        "/api/jobs",
        headers=headers,
        files=[("files", ("xss.md", b"<script>alert(1)</script>", "text/markdown"))],
        data={"metadata": json.dumps({"targets": [{"file_index": 0, "output_format": "html", "options": {}}]})},
    )
    assert resp.status_code == 201
    job_id = resp.json()["job_id"]
    for _ in range(40):
        job = test_client.get(f"/api/jobs/{job_id}").json()
        if job["status"] in {"completed", "failed"}:
            break
        time.sleep(0.05)
    assert job["status"] == "failed"
    assert job["items"][0]["error"]["code"] == "INVALID_INPUT"


def test_archive_traversal_symlink_and_bomb_limits(tmp_path: Path) -> None:
    # ZIP path traversal
    zpath = tmp_path / "trav.zip"
    with zipfile.ZipFile(zpath, "w") as archive:
        archive.writestr("../../outside.txt", "nope")
    with pytest.raises(ConverterError) as exc_zip:
        safe_extract_zip(zpath, tmp_path / "out_zip", (50, 1_000_000, 100.0))
    assert exc_zip.value.code == "ARCHIVE_UNSAFE"

    # TAR symlink rejection
    tpath = tmp_path / "sym.tar"
    with tarfile.open(tpath, "w") as archive:
        info = tarfile.TarInfo("link.txt")
        info.type = tarfile.SYMTYPE
        info.linkname = "/etc/passwd"
        archive.addfile(info)
    with pytest.raises(ConverterError) as exc_tar:
        safe_extract_tar(tpath, tmp_path / "out_tar", (50, 1_000_000, 100.0), "r:")
    assert exc_tar.value.code == "ARCHIVE_UNSAFE"

    # ZIP bomb / ratio limit
    bomb = tmp_path / "bomb.zip"
    with zipfile.ZipFile(bomb, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("zeros.bin", b"\x00" * 1_200_000)
    with pytest.raises(ConverterError) as exc_bomb:
        safe_extract_zip(bomb, tmp_path / "out_bomb", (50, 5_000_000, 10.0))
    assert exc_bomb.value.code == "ARCHIVE_LIMIT"
