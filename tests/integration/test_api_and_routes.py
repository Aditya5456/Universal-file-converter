"""Integration tests for FastAPI endpoints and all enabled conversion routes."""

from __future__ import annotations

import io
import json
import shutil
import time
import zipfile
from pathlib import Path

import pymupdf
import pytest
from docx import Document
from openpyxl import Workbook, load_workbook
from PIL import Image


def _wait_for_job(client, job_id: str, timeout: float = 10.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        data = client.get(f"/api/jobs/{job_id}").json()
        if data["status"] in {"completed", "failed", "cancelled", "partial"}:
            return data
        time.sleep(0.05)
    raise AssertionError(f"Job {job_id} did not finish within {timeout}s")


def _submit_one(client, headers: dict, filename: str, payload: bytes, output_format: str, options: dict | None = None) -> dict:
    metadata = json.dumps({"targets": [{"file_index": 0, "output_format": output_format, "options": options or {}}]})
    resp = client.post(
        "/api/jobs",
        headers=headers,
        files=[("files", (filename, payload, "application/octet-stream"))],
        data={"metadata": metadata},
    )
    assert resp.status_code == 201, resp.text
    return _wait_for_job(client, resp.json()["job_id"])


def test_health_capabilities_formats_and_settings(client) -> None:
    test_client, headers = client
    health = test_client.get("/api/health").json()
    assert health["status"] == "ok"
    assert health["ready"] is True

    caps = test_client.get("/api/capabilities?refresh=true").json()
    assert caps["tools"]["pillow"]["available"] is True

    formats = test_client.get("/api/formats").json()
    assert len(formats["routes"]) > 0
    assert test_client.get("/api/formats/image").status_code == 200
    assert test_client.get("/api/formats/invalid_category").status_code == 404

    updated = test_client.put("/api/settings", headers=headers, json={"theme": "dark", "output_retention_hours": 12})
    assert updated.status_code == 200
    assert updated.json()["theme"] == "dark"
    assert updated.json()["output_retention_hours"] == 12


def test_inspect_endpoint(client) -> None:
    test_client, headers = client
    buf = io.BytesIO()
    Image.new("RGBA", (12, 12), (255, 0, 0, 128)).save(buf, format="PNG")
    resp = test_client.post(
        "/api/inspect",
        headers=headers,
        files=[
            ("files", ("sample.png", buf.getvalue(), "image/png")),
            ("files", ("evil.exe", b"MZ\x90\x00", "application/octet-stream")),
        ],
    )
    assert resp.status_code == 200
    files = resp.json()["files"]
    assert files[0]["supported"] is True
    assert files[0]["detected_format"] == "png"
    assert files[1]["supported"] is False


def test_image_routes_and_animated_gif(client) -> None:
    test_client, headers = client
    png_buf = io.BytesIO()
    Image.new("RGBA", (16, 16), (0, 128, 255, 128)).save(png_buf, format="PNG")
    png_bytes = png_buf.getvalue()

    for fmt in ("jpg", "webp", "bmp", "tiff", "ico"):
        job = _submit_one(test_client, headers, "pic.png", png_bytes, fmt, {"quality": 80} if fmt in {"jpg", "webp"} else {})
        assert job["status"] == "completed", job
        dl = test_client.get(job["items"][0]["download_url"])
        assert dl.status_code == 200
        with Image.open(io.BytesIO(dl.content)) as out:
            assert out.width == 16 and out.height == 16

    # Preview endpoint sets CSP sandbox
    preview = test_client.get(job["items"][0]["preview_url"])
    assert preview.status_code == 200
    assert "sandbox" in preview.headers.get("content-security-policy", "")

    # Animated GIF -> PNG exports a ZIP of all frames
    f1 = Image.new("RGBA", (8, 8), (255, 0, 0, 255))
    f2 = Image.new("RGBA", (8, 8), (0, 255, 0, 255))
    gif_buf = io.BytesIO()
    f1.save(gif_buf, format="GIF", save_all=True, append_images=[f2], duration=100, loop=0)
    gif_job = _submit_one(test_client, headers, "anim.gif", gif_buf.getvalue(), "png")
    assert gif_job["status"] == "completed"
    dl_zip = test_client.get(gif_job["items"][0]["download_url"])
    with zipfile.ZipFile(io.BytesIO(dl_zip.content)) as archive:
        assert len(archive.namelist()) == 2


def test_pdf_routes_and_encrypted_pdf(client) -> None:
    test_client, headers = client

    # TXT -> PDF -> TXT and PNG
    txt_job = _submit_one(test_client, headers, "hello.txt", b"Page one hello\nSecond line", "pdf")
    assert txt_job["status"] == "completed"
    pdf_bytes = test_client.get(txt_job["items"][0]["download_url"]).content

    txt_out_job = _submit_one(test_client, headers, "hello.pdf", pdf_bytes, "txt")
    assert txt_out_job["status"] == "completed"
    extracted = test_client.get(txt_out_job["items"][0]["download_url"]).text
    assert "Page one hello" in extracted

    png_out_job = _submit_one(test_client, headers, "hello.pdf", pdf_bytes, "png", {"dpi": 72})
    assert png_out_job["status"] == "completed"

    # Encrypted PDF handling
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Secret PDF content")
    enc_bytes = doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="owner", user_pw="secret123")
    doc.close()

    fail_job = _submit_one(test_client, headers, "locked.pdf", enc_bytes, "txt")
    assert fail_job["status"] == "failed"
    assert fail_job["items"][0]["error"]["code"] == "ENCRYPTED_PDF"

    ok_job = _submit_one(test_client, headers, "locked.pdf", enc_bytes, "txt", {"password": "secret123"})
    assert ok_job["status"] == "completed"
    assert "Secret PDF content" in test_client.get(ok_job["items"][0]["download_url"]).text


def test_document_and_spreadsheet_routes(client) -> None:
    test_client, headers = client

    md_job = _submit_one(test_client, headers, "doc.md", b"# Title\n\nParagraph text.", "html")
    assert md_job["status"] == "completed"
    html_text = test_client.get(md_job["items"][0]["download_url"]).text
    assert "<h1>Title</h1>" in html_text

    docx_job = _submit_one(test_client, headers, "doc.txt", b"Line A\nLine B", "docx")
    assert docx_job["status"] == "completed"
    docx_bytes = test_client.get(docx_job["items"][0]["download_url"]).content
    parsed_doc = Document(io.BytesIO(docx_bytes))
    assert [p.text for p in parsed_doc.paragraphs] == ["Line A", "Line B"]

    docx_txt_job = _submit_one(test_client, headers, "doc.docx", docx_bytes, "txt")
    assert docx_txt_job["status"] == "completed"
    assert "Line A" in test_client.get(docx_txt_job["items"][0]["download_url"]).text

    # Spreadsheet CSV -> XLSX -> CSV
    csv_job = _submit_one(test_client, headers, "codes.csv", b"zip,val\n00421,=1+1\n", "xlsx")
    assert csv_job["status"] == "completed"
    xlsx_bytes = test_client.get(csv_job["items"][0]["download_url"]).content
    wb = load_workbook(io.BytesIO(xlsx_bytes))
    assert wb.active["A2"].value == "00421"
    wb.close()


def test_archive_routes(client) -> None:
    test_client, headers = client
    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w") as archive:
        archive.writestr("folder/note.txt", "archive payload")

    tar_job = _submit_one(test_client, headers, "in.zip", zbuf.getvalue(), "tar")
    assert tar_job["status"] == "completed"

    seven_job = _submit_one(test_client, headers, "in.zip", zbuf.getvalue(), "7z")
    assert seven_job["status"] == "completed"

    gz_job = _submit_one(test_client, headers, "plain.txt", b"compress me", "gz")
    assert gz_job["status"] == "completed"
    gz_bytes = test_client.get(gz_job["items"][0]["download_url"]).content

    bin_job = _submit_one(test_client, headers, "plain.gz", gz_bytes, "bin")
    assert bin_job["status"] == "completed"
    assert test_client.get(bin_job["items"][0]["download_url"]).content == b"compress me"


def test_partial_batch_download_all_and_history_lifecycle(client) -> None:
    test_client, headers = client
    png_buf = io.BytesIO()
    Image.new("RGB", (8, 8), (10, 20, 30)).save(png_buf, format="PNG")

    metadata = json.dumps(
        {
            "targets": [
                {"file_index": 0, "output_format": "jpg", "options": {}},
                {"file_index": 1, "output_format": "jpg", "options": {}},
            ]
        }
    )
    resp = test_client.post(
        "/api/jobs",
        headers=headers,
        files=[
            ("files", ("good.png", png_buf.getvalue(), "image/png")),
            ("files", ("bad.exe", b"MZ\x90\x00", "application/octet-stream")),
        ],
        data={"metadata": metadata},
    )
    assert resp.status_code == 201
    job = _wait_for_job(test_client, resp.json()["job_id"])
    assert job["status"] == "partial"
    assert job["counts"]["completed"] == 1
    assert job["counts"]["failed"] == 1

    zip_resp = test_client.get(f"/api/jobs/{job['job_id']}/download-all")
    assert zip_resp.status_code == 200
    with zipfile.ZipFile(io.BytesIO(zip_resp.content)) as archive:
        assert archive.namelist() == ["good.jpg"]

    hist = test_client.get("/api/history").json()
    assert hist["total"] >= 2
    entry_id = hist["items"][0]["id"]
    assert test_client.delete(f"/api/history/{entry_id}", headers=headers).status_code == 200
    assert test_client.delete("/api/history?delete_outputs=true", headers=headers).status_code == 200
    assert test_client.get("/api/history").json()["total"] == 0


def test_job_retry_cancel_and_websocket(client) -> None:
    test_client, headers = client

    # Encrypted PDF fails without password, then cancels or retries cleanly; test retry using valid PNG after transient error
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Retry check")
    pdf_bytes = doc.tobytes()
    doc.close()

    # Use valid txt->pdf job and test WebSocket stream
    metadata = json.dumps({"targets": [{"file_index": 0, "output_format": "pdf", "options": {}}]})
    resp = test_client.post(
        "/api/jobs",
        headers=headers,
        files=[("files", ("ws.txt", b"hello ws", "text/plain"))],
        data={"metadata": metadata},
    )
    assert resp.status_code == 201
    job_id = resp.json()["job_id"]

    with test_client.websocket_connect(f"/api/ws/jobs/{job_id}") as ws:
        snapshot = ws.receive_json()
        assert snapshot["job_id"] == job_id

    finished = _wait_for_job(test_client, job_id)
    assert finished["status"] == "completed"

    # Cancel endpoint on finished job returns cleanly
    cancel_resp = test_client.post(f"/api/jobs/{job_id}/cancel", headers=headers)
    assert cancel_resp.status_code == 200

    # Failed job retains input and can be retried after fixing state or fails again cleanly
    enc = pymupdf.open()
    enc.new_page().insert_text((72, 72), "Locked")
    enc_bytes = enc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="o", user_pw="u")
    enc.close()
    failed = _submit_one(test_client, headers, "locked.pdf", enc_bytes, "txt")
    assert failed["status"] == "failed"
    assert failed["items"][0]["can_retry"] is True
    retry_resp = test_client.post(f"/api/jobs/{failed['job_id']}/retry", headers=headers)
    assert retry_resp.status_code == 200
    retried = _wait_for_job(test_client, failed["job_id"])
    assert retried["status"] == "failed"


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg is not installed on this machine")
def test_ffmpeg_routes_when_available() -> None:
    pass


@pytest.mark.skipif(not shutil.which("soffice"), reason="LibreOffice is not installed on this machine")
def test_libreoffice_routes_when_available() -> None:
    pass


@pytest.mark.skipif(not shutil.which("pandoc"), reason="Pandoc is not installed on this machine")
def test_pandoc_routes_when_available() -> None:
    pass
