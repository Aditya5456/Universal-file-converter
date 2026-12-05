"""Archive repacking with traversal and decompression limits."""

from __future__ import annotations

import gzip
import tarfile
import zipfile
from pathlib import Path

from converters.base import ConversionRoute, ConverterError, ConvertContext, ConvertResult, OptionField, UnsafePath, check_cancel
from backend.app.core.security import assert_member_name, resolve_under

LEVEL = OptionField("compression_level", "integer", "Compression level", 6, 0, 9)


def _limits(ctx: ConvertContext) -> tuple[int, int, float]:
    return (
        int(ctx.limits["max_archive_entries"]),
        int(ctx.limits["max_archive_bytes"]),
        float(ctx.limits["max_archive_ratio"]),
    )


def _copy_limited(source, destination: Path, remaining: list[int]) -> int:
    written = 0
    with destination.open("wb") as handle:
        while True:
            chunk = source.read(64 * 1024)
            if not chunk:
                break
            written += len(chunk)
            remaining[0] -= len(chunk)
            if remaining[0] < 0:
                raise ConverterError("ARCHIVE_LIMIT", "The archive expands beyond the size limit.")
            handle.write(chunk)
    return written


def _reject_ratio(uncompressed: int, compressed: int, ratio: float) -> None:
    if compressed > 0 and uncompressed >= 1_000_000 and uncompressed / compressed > ratio:
        raise ConverterError("ARCHIVE_LIMIT", "The archive compression ratio is too high.")


def safe_extract_zip(path: Path, dest: Path, limits: tuple[int, int, float]) -> list[str]:
    max_entries, max_bytes, ratio = limits
    names: list[str] = []
    seen: set[str] = set()
    remaining = [max_bytes]
    with zipfile.ZipFile(path) as archive:
        infos = [info for info in archive.infolist() if not info.is_dir()]
        if len(infos) > max_entries:
            raise ConverterError("ARCHIVE_LIMIT", "The archive has too many files.")
        declared = sum(info.file_size for info in infos)
        compressed = sum(max(info.compress_size, 1) for info in infos)
        if declared > max_bytes:
            raise ConverterError("ARCHIVE_LIMIT", "The archive expands beyond the size limit.")
        _reject_ratio(declared, compressed, ratio)
        for info in infos:
            try:
                relative = assert_member_name(info.filename)
            except UnsafePath as exc:
                raise ConverterError("ARCHIVE_UNSAFE", "The archive contains an unsafe path and was rejected.") from exc
            if relative.lower() in seen:
                raise ConverterError("ARCHIVE_UNSAFE", "The archive contains conflicting entry names.")
            seen.add(relative.lower())
            target = resolve_under(dest, dest / relative)
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info, "r") as source:
                _copy_limited(source, target, remaining)
            names.append(relative)
    if not names:
        raise ConverterError("INVALID_INPUT", "The archive has no files.")
    return names


def safe_extract_tar(path: Path, dest: Path, limits: tuple[int, int, float], mode: str) -> list[str]:
    max_entries, max_bytes, ratio = limits
    names: list[str] = []
    seen: set[str] = set()
    remaining = [max_bytes]
    with tarfile.open(path, mode) as archive:
        members = [member for member in archive.getmembers() if member.isfile()]
        if any(member.issym() or member.islnk() or member.isdev() for member in archive.getmembers()):
            raise ConverterError("ARCHIVE_UNSAFE", "The archive contains a link or special file and was rejected.")
        if len(members) > max_entries:
            raise ConverterError("ARCHIVE_LIMIT", "The archive has too many files.")
        declared = sum(member.size for member in members)
        if declared > max_bytes:
            raise ConverterError("ARCHIVE_LIMIT", "The archive expands beyond the size limit.")
        _reject_ratio(declared, max(path.stat().st_size, 1), ratio)
        for member in members:
            try:
                relative = assert_member_name(member.name)
            except UnsafePath as exc:
                raise ConverterError("ARCHIVE_UNSAFE", "The archive contains an unsafe path and was rejected.") from exc
            if relative.lower() in seen:
                raise ConverterError("ARCHIVE_UNSAFE", "The archive contains conflicting entry names.")
            seen.add(relative.lower())
            extracted = archive.extractfile(member)
            if extracted is None:
                raise ConverterError("ARCHIVE_UNSAFE", "The archive contains an unreadable entry.")
            target = resolve_under(dest, dest / relative)
            target.parent.mkdir(parents=True, exist_ok=True)
            with extracted:
                _copy_limited(extracted, target, remaining)
            names.append(relative)
    if not names:
        raise ConverterError("INVALID_INPUT", "The archive has no files.")
    return names


def safe_extract_7z(path: Path, dest: Path, limits: tuple[int, int, float]) -> list[str]:
    import py7zr
    from py7zr.io import Py7zIO, WriterFactory

    class _Limited7zFile(Py7zIO):
        def __init__(self, target: Path, remaining: list[int]) -> None:
            target.parent.mkdir(parents=True, exist_ok=True)
            self._handle = target.open("wb")
            self._remaining = remaining
            self._written = 0

        def write(self, s: bytes | bytearray) -> int:
            chunk = bytes(s)
            self._remaining[0] -= len(chunk)
            if self._remaining[0] < 0:
                self._handle.close()
                raise ConverterError("ARCHIVE_LIMIT", "The archive expands beyond the size limit.")
            self._handle.write(chunk)
            self._written += len(chunk)
            return len(chunk)

        def read(self, size: int | None = None) -> bytes:
            return b""

        def seek(self, offset: int, whence: int = 0) -> int:
            return 0

        def seekable(self) -> bool:
            return False

        def flush(self) -> None:
            if not self._handle.closed:
                self._handle.flush()

        def size(self) -> int:
            return self._written

        def close(self) -> None:
            if not self._handle.closed:
                self._handle.close()

    class _Limited7zFactory(WriterFactory):
        def __init__(self, mapping: dict[str, Path], remaining: list[int]) -> None:
            self._mapping = mapping
            self._remaining = remaining

        def create(self, filename: str) -> Py7zIO:
            target = self._mapping.get(filename)
            if target is None:
                raise ConverterError("ARCHIVE_UNSAFE", "The archive contains an unexpected entry.")
            return _Limited7zFile(target, self._remaining)

    max_entries, max_bytes, ratio = limits
    remaining = [max_bytes]
    with py7zr.SevenZipFile(path, "r") as archive:
        entries = list(archive.list())
        if any(entry.is_symlink for entry in entries):
            raise ConverterError("ARCHIVE_UNSAFE", "The archive contains a link or special file and was rejected.")
        files = [entry for entry in entries if not entry.is_directory]
        if len(files) > max_entries:
            raise ConverterError("ARCHIVE_LIMIT", "The archive has too many files.")
        declared = sum(int(getattr(entry, "uncompressed", 0) or 0) for entry in files)
        if declared > max_bytes:
            raise ConverterError("ARCHIVE_LIMIT", "The archive expands beyond the size limit.")
        _reject_ratio(declared, max(path.stat().st_size, 1), ratio)
        mapping: dict[str, Path] = {}
        seen: set[str] = set()
        names: list[str] = []
        for entry in files:
            try:
                relative = assert_member_name(entry.filename)
            except UnsafePath as exc:
                raise ConverterError("ARCHIVE_UNSAFE", "The archive contains an unsafe path and was rejected.") from exc
            if relative.lower() in seen:
                raise ConverterError("ARCHIVE_UNSAFE", "The archive contains conflicting entry names.")
            seen.add(relative.lower())
            mapping[entry.filename] = resolve_under(dest, dest / relative)
            names.append(relative)
        if not names:
            raise ConverterError("INVALID_INPUT", "The archive has no files.")
        factory = _Limited7zFactory(mapping, remaining)
        archive.extract(targets=list(mapping.keys()), factory=factory)
    return names


def _pack(folder: Path, destination: Path, fmt: str, level: int) -> None:
    files = [path for path in folder.rglob("*") if path.is_file() and not path.is_symlink()]
    if fmt == "zip":
        with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=level) as archive:
            for file_path in files:
                archive.write(file_path, arcname=file_path.relative_to(folder).as_posix())
    elif fmt == "tar":
        with tarfile.open(destination, "w") as archive:
            for file_path in files:
                archive.add(file_path, arcname=file_path.relative_to(folder).as_posix(), recursive=False)
    elif fmt == "tgz":
        with tarfile.open(destination, "w:gz", compresslevel=level) as archive:
            for file_path in files:
                archive.add(file_path, arcname=file_path.relative_to(folder).as_posix(), recursive=False)
    elif fmt == "7z":
        import py7zr

        with py7zr.SevenZipFile(destination, "w") as archive:
            for file_path in files:
                archive.write(file_path, arcname=file_path.relative_to(folder).as_posix())
    else:
        raise ConverterError("UNSUPPORTED_CONVERSION", "This archive output is not implemented.")


def validate_archive(path: Path) -> None:
    suffix = path.name.lower()
    if suffix.endswith(".zip"):
        with zipfile.ZipFile(path) as archive:
            bad = archive.testzip()
            if bad is not None or not archive.namelist():
                raise ConverterError("OUTPUT_INVALID", "The ZIP output failed validation.")
    elif suffix.endswith(".tgz") or suffix.endswith(".tar.gz"):
        with tarfile.open(path, "r:gz") as archive:
            if not archive.getmembers():
                raise ConverterError("OUTPUT_INVALID", "The tar.gz output failed validation.")
    elif suffix.endswith(".tar"):
        with tarfile.open(path, "r") as archive:
            if not archive.getmembers():
                raise ConverterError("OUTPUT_INVALID", "The TAR output failed validation.")
    elif suffix.endswith(".7z"):
        import py7zr

        with py7zr.SevenZipFile(path, "r") as archive:
            if not archive.getnames():
                raise ConverterError("OUTPUT_INVALID", "The 7z output failed validation.")
    elif suffix.endswith(".gz"):
        with gzip.open(path, "rb") as handle:
            if not handle.read(1):
                raise ConverterError("OUTPUT_INVALID", "The gzip output is empty.")
    else:
        if path.stat().st_size <= 0:
            raise ConverterError("OUTPUT_INVALID", "The decompressed file is empty.")


def repack(ctx: ConvertContext) -> ConvertResult:
    check_cancel(ctx)
    ctx.report("Reading archive", None)
    source = ctx.options["_input_format"]
    target = ctx.output_format
    unpack = ctx.work_dir / "unpack"
    unpack.mkdir()
    limits = _limits(ctx)
    if source == "zip":
        safe_extract_zip(ctx.input_path, unpack, limits)
    elif source == "tar":
        safe_extract_tar(ctx.input_path, unpack, limits, "r:")
    elif source == "tgz":
        safe_extract_tar(ctx.input_path, unpack, limits, "r:gz")
    elif source == "7z":
        safe_extract_7z(ctx.input_path, unpack, limits)
    else:
        raise ConverterError("UNSUPPORTED_CONVERSION", "This archive input is not implemented.")
    extension = {"zip": "zip", "tar": "tar", "tgz": "tgz", "7z": "7z"}[target]
    destination = ctx.work_dir / f"output.{extension}"
    ctx.report("Writing archive", None)
    _pack(unpack, destination, target, int(ctx.options.get("compression_level", 6)))
    return ConvertResult(destination, "Entries were copied into a new archive after path and size checks. Files inside were not launched.")


def pack_single(ctx: ConvertContext) -> ConvertResult:
    check_cancel(ctx)
    target = ctx.output_format
    level = int(ctx.options.get("compression_level", 6))
    arcname = f"{ctx.output_stem}.bin"
    if target == "zip":
        destination = ctx.work_dir / "output.zip"
        with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=level) as archive:
            archive.write(ctx.input_path, arcname=arcname)
        return ConvertResult(destination, "The file was stored in a new ZIP. The original was not modified.")
    if target == "gz":
        destination = ctx.work_dir / "output.gz"
        with (
            ctx.input_path.open("rb") as source,
            destination.open("wb") as raw_out,
            gzip.GzipFile(filename=arcname, mode="wb", compresslevel=level, fileobj=raw_out) as handle,
        ):
            while chunk := source.read(64 * 1024):
                handle.write(chunk)
        return ConvertResult(destination, "Gzip compresses this one file. It is not a multi-file archive. Use ZIP or TAR for several files.")
    raise ConverterError("UNSUPPORTED_CONVERSION", "This pack format is not implemented.")


def unpack_gzip(ctx: ConvertContext) -> ConvertResult:
    check_cancel(ctx)
    destination = ctx.work_dir / "output.bin"
    remaining = int(ctx.limits["max_archive_bytes"])
    with gzip.open(ctx.input_path, "rb") as source, destination.open("wb") as handle:
        while chunk := source.read(64 * 1024):
            remaining -= len(chunk)
            if remaining < 0:
                raise ConverterError("ARCHIVE_LIMIT", "The gzip stream expands beyond the size limit.")
            handle.write(chunk)
    if destination.stat().st_size <= 0:
        raise ConverterError("INVALID_INPUT", "The gzip stream is empty.")
    return ConvertResult(destination, "Gzip was decompressed to a single file. It was not executed.")


def _repack(source: str):
    def _convert(ctx: ConvertContext) -> ConvertResult:
        ctx.options = dict(ctx.options)
        ctx.options["_input_format"] = source
        return repack(ctx)

    return _convert


def build_routes() -> list[ConversionRoute]:
    routes = []
    repacks = [
        ("zip", "tar"), ("zip", "tgz"), ("zip", "7z"),
        ("tar", "zip"), ("tar", "tgz"), ("tar", "7z"),
        ("tgz", "zip"), ("tgz", "tar"), ("tgz", "7z"),
        ("7z", "zip"), ("7z", "tar"),
    ]
    for source, target in repacks:
        tools = ("py7zr",) if "7z" in {source, target} else ()
        routes.append(
            ConversionRoute(
                id=f"archive.{source}.{target}",
                category="archive",
                input_format=source,
                output_format=target,
                label={"zip": "ZIP", "tar": "TAR", "tgz": "TAR.GZ", "7z": "7Z"}[target],
                converter=_repack(source),
                required_tools=tools,
                options=(LEVEL,),
                validate_output=validate_archive,
                notes="Repacks archive entries after rejecting path traversal, links, and oversized expansions.",
            )
        )
    routes.append(
        ConversionRoute(
            id="archive.any.zip",
            category="archive",
            input_format="*",
            output_format="zip",
            label="ZIP",
            converter=pack_single,
            required_tools=(),
            options=(LEVEL,),
            validate_output=validate_archive,
            notes="Stores this single file in a ZIP. It does not bundle other files.",
        )
    )
    routes.append(
        ConversionRoute(
            id="archive.any.gz",
            category="archive",
            input_format="*",
            output_format="gz",
            label="GZIP",
            converter=pack_single,
            required_tools=(),
            options=(LEVEL,),
            validate_output=validate_archive,
            notes="Compresses this one file with gzip. Gzip is not a multi-file archive.",
        )
    )
    routes.append(
        ConversionRoute(
            id="archive.gz.bin",
            category="archive",
            input_format="gz",
            output_format="bin",
            label="Decompressed file",
            converter=unpack_gzip,
            required_tools=(),
            options=(),
            validate_output=validate_archive,
            notes="Decompresses a single gzip stream. The result is not launched.",
        )
    )
    return routes
