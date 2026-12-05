"""Content-first file type detection. Extensions are hints, never proof."""

from __future__ import annotations

import gzip
import tarfile
import zipfile
from dataclasses import dataclass
from pathlib import Path

from backend.app.core.security import DENY_EXTENSIONS, SecurityError, extension_of

TEXT_FORMATS = {"txt", "md", "html", "csv", "tsv", "rtf"}
OLE2_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
EBML_MAGIC = b"\x1a\x45\xdf\xa3"
ASF_MAGIC = b"\x30\x26\xb2\x75\x8e\x66\xcf\x11"


@dataclass(frozen=True)
class DetectedFile:
    format: str
    confidence: str
    detail: str
    claimed_extension: str


def _inspect_zip(path: Path) -> str:
    try:
        with zipfile.ZipFile(path) as archive:
            names = set(archive.namelist())
            if "word/document.xml" in names:
                return "docx"
            if "xl/workbook.xml" in names:
                return "xlsx"
            if "ppt/presentation.xml" in names:
                return "pptx"
            if "mimetype" in names:
                mime = archive.read("mimetype").decode("utf-8", "replace").strip()
                if mime == "application/vnd.oasis.opendocument.text":
                    return "odt"
                if mime == "application/vnd.oasis.opendocument.spreadsheet":
                    return "ods"
                if mime == "application/vnd.oasis.opendocument.presentation":
                    return "odp"
                if mime == "application/epub+zip":
                    return "epub"
            return "zip"
    except Exception:
        return ""


def _inspect_gzip(path: Path, ext_hint: str) -> str:
    if ext_hint == "tgz":
        try:
            with tarfile.open(path, "r:gz") as archive:
                archive.getmembers()
            return "tgz"
        except Exception:
            pass
    try:
        with gzip.open(path, "rb") as handle:
            head = handle.read(512)
        if len(head) >= 262 and head[257:262] == b"ustar":
            return "tgz"
    except Exception:
        return ""
    return "gz"


def _is_tar(path: Path, header: bytes) -> bool:
    if len(header) >= 262 and header[257:262] == b"ustar":
        return True
    try:
        return tarfile.is_tarfile(path)
    except Exception:
        return False


def _detect_binary_signature(path: Path, header: bytes, ext_hint: str) -> str:
    if header.startswith(b"MZ") or header.startswith(b"\x7fELF") or header.startswith(b"\xfe\xed\xfa"):
        return "__executable__"
    if header.startswith(b"%PDF-"):
        return "pdf"
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if header.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if header.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if header.startswith(b"BM"):
        return "bmp"
    if header.startswith((b"II*\x00", b"MM\x00*")):
        return "tiff"
    if header.startswith(b"\x00\x00\x01\x00"):
        return "ico"
    if header.startswith(b"RIFF") and len(header) >= 12:
        fourcc = header[8:12]
        if fourcc == b"WEBP":
            return "webp"
        if fourcc == b"WAVE":
            return "wav"
        if fourcc == b"AVI ":
            return "avi"
    if header.startswith(b"7z\xbc\xaf\x27\x1c"):
        return "7z"
    if header.startswith(b"\x1f\x8b"):
        return _inspect_gzip(path, ext_hint)
    if header.startswith((b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")):
        return _inspect_zip(path)
    if header.startswith(OLE2_MAGIC):
        if ext_hint in {"doc", "xls", "ppt"}:
            return ext_hint
        return "ole2"
    if header.startswith(b"fLaC"):
        return "flac"
    if header.startswith(b"OggS"):
        return "ogg"
    if header.startswith(b"ID3") or (len(header) >= 2 and header[0] == 0xFF and (header[1] & 0xF6) == 0xF0):
        if header.startswith(b"\xff\xf1") or header.startswith(b"\xff\xf9"):
            return "aac"
        return "mp3"
    if len(header) >= 2 and header[0] == 0xFF and (header[1] & 0xE0) == 0xE0:
        return "mp3"
    if len(header) >= 12 and header[4:8] == b"ftyp":
        brand = header[8:12]
        if brand == b"M4A ":
            return "m4a"
        if brand == b"qt  ":
            return "mov"
        if ext_hint in {"m4a", "mov", "mp4"}:
            return ext_hint
        return "mp4"
    if header.startswith(EBML_MAGIC):
        if b"webm" in header.lower():
            return "webm"
        if ext_hint in {"webm", "mkv"}:
            return ext_hint
        return "mkv"
    if header.startswith(ASF_MAGIC):
        return "wmv"
    if _is_tar(path, header):
        return "tar"
    if header.lstrip().startswith(b"{\\rtf"):
        return "rtf"
    return ""


def _is_utf8_text(path: Path) -> tuple[bool, str]:
    try:
        sample = path.read_bytes()[:65536]
    except OSError:
        return False, ""
    if b"\x00" in sample:
        return False, ""
    for encoding in ("utf-8-sig", "utf-8"):
        try:
            text = sample.decode(encoding)
            return True, text
        except UnicodeDecodeError:
            continue
    return False, ""


def detect_file_type(path: Path, filename: str) -> DetectedFile:
    ext = extension_of(filename)
    if ext in DENY_EXTENSIONS:
        raise SecurityError("UNSUPPORTED_FILE", "Executable and script files are rejected for safety.")
    if not path.exists() or path.stat().st_size <= 0:
        raise SecurityError("EMPTY_FILE", "The uploaded file is empty.")

    with path.open("rb") as handle:
        header = handle.read(1024)

    signature = _detect_binary_signature(path, header, ext)
    if signature == "__executable__":
        raise SecurityError("UNSUPPORTED_FILE", "Executable binaries cannot be converted.")

    if signature:
        if ext in TEXT_FORMATS and signature not in {"rtf"}:
            raise SecurityError(
                "TYPE_MISMATCH",
                f"File contents look like {signature.upper()}, not {ext.upper()}.",
            )
        if ext and ext != signature and not (ext == "gz" and signature == "tgz"):
            # Allow known container/extension aliases (e.g. .mp4 containing quicktime or .zip/.docx)
            zip_office = {"docx", "xlsx", "pptx", "odt", "ods", "odp", "epub"}
            if not (signature == "zip" and ext in zip_office) and not (signature in zip_office and ext == signature):
                return DetectedFile(
                    format=signature,
                    confidence="signature",
                    detail=f"Detected as {signature.upper()} from file contents (extension was .{ext}).",
                    claimed_extension=ext,
                )
        return DetectedFile(
            format=signature,
            confidence="signature",
            detail=f"Verified {signature.upper()} signature.",
            claimed_extension=ext,
        )

    is_text, sample_text = _is_utf8_text(path)
    if is_text:
        lowered = sample_text.lstrip().lower()
        if ext in {"txt", "md", "html", "csv", "tsv"}:
            return DetectedFile(
                format=ext,
                confidence="text",
                detail=f"Verified UTF-8 {ext.upper()} text.",
                claimed_extension=ext,
            )
        if lowered.startswith("<!doctype html") or "<html" in lowered[:512]:
            return DetectedFile(
                format="html",
                confidence="text",
                detail="Detected HTML document from content.",
                claimed_extension=ext,
            )
        return DetectedFile(
            format="txt",
            confidence="text",
            detail="Detected UTF-8 plain text.",
            claimed_extension=ext,
        )

    raise SecurityError("UNSUPPORTED_FILE", "The file format could not be identified or is not supported.")
