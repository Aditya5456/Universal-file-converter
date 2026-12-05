"""Unit tests verifying fixes across core and converter modules."""

from __future__ import annotations

import csv
import io
import threading
import zipfile
from pathlib import Path
from unittest.mock import patch

import py7zr
import pymupdf
import pytest
from openpyxl import Workbook
from PIL import Image

from backend.app.core.config import get_settings
from converters.archive_converter import repack, safe_extract_7z, safe_extract_zip, validate_archive
from converters.base import ConvertContext, ConverterError
from converters.document_converter import _validate_any
from converters.image_converter import convert_image, validate_image
from converters.media_converter import convert_audio, validate_media
from converters.pdf_converter import convert_image_to_pdf, convert_pdf_images, convert_text_to_pdf, validate_pdf
from converters.proc import public_tool_error, run_command
from converters.spreadsheet_converter import convert_table, validate_table


def _ctx(
    input_path: Path,
    work_dir: Path,
    output_format: str,
    options: dict | None = None,
    limits: dict | None = None,
    capabilities: dict | None = None,
) -> ConvertContext:
    default_limits = get_settings().limits()
    if limits:
        default_limits.update(limits)
    return ConvertContext(
        input_path=input_path,
        output_dir=work_dir,
        work_dir=work_dir,
        output_stem="output",
        output_format=output_format,
        options=options or {},
        timeout_sec=30,
        limits=default_limits,
        cancel_event=threading.Event(),
        report=lambda _stage, _pct: None,
        item_id="test-item",
        capabilities=capabilities or {},
    )


def test_csv_to_tsv_and_tsv_to_csv_delimiters(tmp_path: Path) -> None:
    csv_in = tmp_path / "in.csv"
    csv_in.write_text("code,formula\n00123,=SUM(A1:A2)\n", encoding="utf-8")
    work1 = tmp_path / "w1"
    work1.mkdir()
    res1 = convert_table(_ctx(csv_in, work1, "tsv", {"_input_format": "csv", "delimiter": "comma", "safe_csv": True}))
    validate_table(res1.path)
    tsv_lines = res1.path.read_text(encoding="utf-8").splitlines()
    assert tsv_lines == ["code\tformula", "00123\t'=SUM(A1:A2)"]

    work2 = tmp_path / "w2"
    work2.mkdir()
    res2 = convert_table(_ctx(res1.path, work2, "csv", {"_input_format": "tsv", "delimiter": "semicolon", "safe_csv": False}))
    validate_table(res2.path)
    csv_lines = res2.path.read_text(encoding="utf-8").splitlines()
    assert csv_lines == ["code;formula", "00123;'=SUM(A1:A2)"]


def test_xlsx_multisheet_sanitized_collision_keeps_both_sheets(tmp_path: Path) -> None:
    wb = Workbook()
    ws1 = wb.active
    ws1.title = "Sales!1"
    ws1.append(["a", "1"])
    ws2 = wb.create_sheet("Sales@1")
    ws2.append(["b", "2"])
    xlsx_path = tmp_path / "sheets.xlsx"
    wb.save(xlsx_path)

    work = tmp_path / "w"
    work.mkdir()
    res = convert_table(_ctx(xlsx_path, work, "csv", {"_input_format": "xlsx", "sheet": "__all__"}))
    validate_table(res.path)
    with zipfile.ZipFile(res.path) as archive:
        names = archive.namelist()
        assert len(names) == 2
        assert len(set(names)) == 2
        contents = {name: list(csv.reader(io.StringIO(archive.read(name).decode("utf-8")))) for name in names}
        assert sorted(contents.values()) == [[["a", "1"]], [["b", "2"]]]


def test_archive_7z_roundtrip_and_limits(tmp_path: Path) -> None:
    src_file = tmp_path / "hello.txt"
    src_file.write_text("hello 7z world" * 100, encoding="utf-8")
    seven_path = tmp_path / "sample.7z"
    with py7zr.SevenZipFile(seven_path, "w") as archive:
        archive.write(src_file, arcname="nested/hello.txt")

    work = tmp_path / "w"
    work.mkdir()
    res = repack(_ctx(seven_path, work, "zip", {"_input_format": "7z", "compression_level": 6}))
    validate_archive(res.path)
    with zipfile.ZipFile(res.path) as archive:
        assert archive.namelist() == ["nested/hello.txt"]
        assert archive.read("nested/hello.txt").decode("utf-8") == "hello 7z world" * 100

    # Streaming byte limit enforcement during 7z extraction
    dest_limit = tmp_path / "limit_unpack"
    dest_limit.mkdir()
    with pytest.raises(ConverterError) as exc_info:
        safe_extract_7z(seven_path, dest_limit, (10, 50, 1000.0))
    assert exc_info.value.code == "ARCHIVE_LIMIT"


def test_archive_7z_and_zip_unsafe_entries(tmp_path: Path) -> None:
    bad_7z = tmp_path / "bad.7z"
    f = tmp_path / "payload.txt"
    f.write_text("x", encoding="utf-8")
    with py7zr.SevenZipFile(bad_7z, "w") as archive:
        archive.write(f, arcname="../escape.txt")
    with pytest.raises(ConverterError) as exc_info:
        safe_extract_7z(bad_7z, tmp_path / "u1", (10, 10_000, 100.0))
    assert exc_info.value.code == "ARCHIVE_UNSAFE"

    bad_zip = tmp_path / "collide.zip"
    with zipfile.ZipFile(bad_zip, "w") as archive:
        archive.writestr("a?b.txt", "first")
        archive.writestr("a!b.txt", "second")
    with pytest.raises(ConverterError) as exc_info2:
        safe_extract_zip(bad_zip, tmp_path / "u2", (10, 10_000, 100.0))
    assert exc_info2.value.code == "ARCHIVE_UNSAFE"


def test_pdf_text_wrapping_and_image_to_pdf(tmp_path: Path) -> None:
    long_token = "END_MARKER_98765"
    long_line = ("word " * 45) + long_token
    txt_path = tmp_path / "long.txt"
    txt_path.write_text(long_line, encoding="utf-8")

    work = tmp_path / "pdf_w"
    work.mkdir()
    res = convert_text_to_pdf(_ctx(txt_path, work, "pdf"))
    validate_pdf(res.path)
    with pymupdf.open(res.path) as doc:
        extracted = doc[0].get_text()
    assert long_token in extracted

    # Render PDF -> JPG without double compression error
    work_jpg = tmp_path / "pdf_jpg"
    work_jpg.mkdir()
    res_jpg = convert_pdf_images(_ctx(res.path, work_jpg, "jpg", {"dpi": 72, "quality": 85}))
    validate_image(res_jpg.path)

    # Image -> PDF pixel limit check
    img_path = tmp_path / "tiny.png"
    Image.new("RGBA", (20, 10), (10, 20, 30, 128)).save(img_path)
    with pytest.raises(ConverterError) as exc_info:
        convert_image_to_pdf(_ctx(img_path, tmp_path / "pdf_lim", "pdf", limits={"max_image_pixels": 100}))
    assert exc_info.value.code == "LIMIT_EXCEEDED"


def test_image_converter_bmp_background_and_pixel_limit_no_global_mutation(tmp_path: Path) -> None:
    original_max = Image.MAX_IMAGE_PIXELS
    img_path = tmp_path / "alpha.png"
    Image.new("RGBA", (10, 10), (0, 0, 0, 0)).save(img_path)

    work = tmp_path / "img_w"
    work.mkdir()
    res = convert_image(_ctx(img_path, work, "bmp", {"background": "#123456"}))
    validate_image(res.path)
    with Image.open(res.path) as out:
        assert out.getpixel((0, 0)) == (0x12, 0x34, 0x56)

    with pytest.raises(ConverterError) as exc_info:
        convert_image(_ctx(img_path, work, "png", limits={"max_image_pixels": 50}))
    assert exc_info.value.code == "LIMIT_EXCEEDED"
    assert Image.MAX_IMAGE_PIXELS == original_max


def test_document_validate_any_checks_xlsx_and_zip_containers(tmp_path: Path) -> None:
    bad_xlsx = tmp_path / "broken.xlsx"
    bad_xlsx.write_bytes(b"not an xlsx")
    with pytest.raises(Exception):
        _validate_any(bad_xlsx)

    bad_odt = tmp_path / "broken.odt"
    bad_odt.write_bytes(b"not an odt")
    with pytest.raises(ConverterError) as exc_info:
        _validate_any(bad_odt)
    assert exc_info.value.code == "OUTPUT_INVALID"


def test_media_trim_uses_duration_and_validate_media(tmp_path: Path) -> None:
    src = tmp_path / "in.wav"
    src.write_bytes(b"RIFFdata")
    work = tmp_path / "media_w"
    work.mkdir()

    captured_args: list[str] = []

    def fake_run(args, **_kwargs):
        captured_args.extend(args)
        Path(args[-1]).write_bytes(b"fake-mp3")

    probe_info = {
        "streams": [{"codec_type": "audio", "sample_rate": "44100"}],
        "format": {"duration": "20.0"},
    }
    caps = {
        "executables": {"ffmpeg": "ffmpeg", "ffprobe": "ffprobe"},
        "encoders": ["libmp3lame"],
    }
    with patch("converters.media_converter._ffprobe_with_exe", return_value=probe_info), patch(
        "converters.media_converter.run_command", side_effect=fake_run
    ):
        res = convert_audio(
            _ctx(
                src,
                work,
                "mp3",
                {"trim_start": 10, "trim_end": 15, "bitrate": "192k"},
                capabilities=caps,
            )
        )
    assert res.path.exists()
    assert "-ss" in captured_args and captured_args[captured_args.index("-ss") + 1] == "10.0"
    assert "-t" in captured_args and captured_args[captured_args.index("-t") + 1] == "5.0"
    assert "-to" not in captured_args

    empty = tmp_path / "empty.mp3"
    empty.write_bytes(b"")
    with pytest.raises(ConverterError):
        validate_media(empty)


def test_proc_error_redaction_and_popen_failure_closes_handle(tmp_path: Path) -> None:
    msg = public_tool_error(r"Failed C:\Users\Alice\secret.txt and /var/tmp/doc.pdf for audio/mpeg")
    assert "Alice" not in msg
    assert "/var/tmp/doc.pdf" not in msg
    assert "audio/mpeg" in msg

    with pytest.raises(FileNotFoundError):
        run_command(
            ["definitely_nonexistent_binary_12345"],
            timeout=5,
            cwd=tmp_path,
            cancel_event=threading.Event(),
            item_id="missing",
            processes=None,
        )
    # Verify tool-stderr.txt is not locked after Popen failure (can unlink on Windows)
    err_file = tmp_path / "tool-stderr.txt"
    assert err_file.exists()
    err_file.unlink()
