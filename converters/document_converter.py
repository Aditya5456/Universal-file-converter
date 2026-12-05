"""Text, HTML, Markdown, and DOCX routes that do not need Pandoc or LibreOffice.

Pandoc and LibreOffice routes are registered separately and stay hidden until those tools exist.
"""

from __future__ import annotations

import html
import shutil
import zipfile
from html.parser import HTMLParser
from pathlib import Path

import markdown
from docx import Document

from converters.base import ConversionRoute, ConverterError, ConvertContext, ConvertResult, check_cancel
from converters.proc import run_command

PANDOC_FORMATS = {
    "md": "markdown",
    "docx": "docx",
    "html": "html",
    "txt": "plain",
    "odt": "odt",
    "rtf": "rtf",
    "epub": "epub",
}
LIBRE_TARGETS = {"pdf": "pdf", "docx": "docx", "odt": "odt", "txt": "txt", "pptx": "pptx", "odp": "odp", "xlsx": "xlsx", "csv": "csv"}


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag.lower() in {"script", "style"}:
            self._skip += 1

    def handle_endtag(self, tag):
        if tag.lower() in {"script", "style"} and self._skip:
            self._skip -= 1
        if tag.lower() in {"p", "div", "br", "h1", "h2", "h3", "li", "tr"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def read_utf8(path: Path) -> str:
    raw = path.read_bytes()
    if b"\x00" in raw:
        raise ConverterError("INVALID_INPUT", "This file is not UTF-8 text.")
    for encoding in ("utf-8-sig", "utf-8"):
        try:
            return raw.decode(encoding).replace("\r\n", "\n").replace("\r", "\n")
        except UnicodeDecodeError:
            continue
    raise ConverterError("INVALID_INPUT", "This text file is not valid UTF-8.")


def html_to_text(source: str) -> str:
    parser = _TextExtractor()
    parser.feed(source)
    lines = "".join(parser.parts).replace("\r\n", "\n")
    return "\n".join(line.rstrip() for line in lines.splitlines()).strip() + "\n"


def validate_utf8_file(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    if not text.strip():
        raise ConverterError("OUTPUT_INVALID", "The text output is empty.")


def validate_html(path: Path) -> None:
    text = path.read_text(encoding="utf-8").lower()
    if "<html" not in text or "<script" in text:
        raise ConverterError("OUTPUT_INVALID", "The HTML output failed validation.")


def validate_docx(path: Path) -> None:
    document = Document(path)
    if document.paragraphs is None:
        raise ConverterError("OUTPUT_INVALID", "The DOCX output could not be opened.")


def _write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")


def _convert_known(ctx: ConvertContext, text: str) -> ConvertResult:
    target = ctx.output_format
    source_format = ctx.options.get("_input_format", "")
    if source_format == "docx" or (not text and ctx.input_path.read_bytes().startswith(b"PK")):
        document = Document(ctx.input_path)
        paragraphs = [paragraph.text for paragraph in document.paragraphs]
        text = "\n".join(paragraphs).strip() + "\n"
        if target == "txt":
            destination = ctx.work_dir / "output.txt"
            _write(destination, text)
            return ConvertResult(destination, "DOCX paragraphs are exported as UTF-8 text. Layout, comments, and images are omitted.")
        if target == "html":
            body = "\n".join(f"<p>{html.escape(paragraph.text)}</p>" for paragraph in document.paragraphs)
            destination = ctx.work_dir / "output.html"
            _write(destination, f"<!DOCTYPE html><html><head><meta charset=\"utf-8\"></head><body>{body}</body></html>")
            return ConvertResult(destination, "DOCX paragraphs become HTML paragraphs. Scripts are not included.")
    if source_format == "html":
        text = html_to_text(read_utf8(ctx.input_path))
    elif source_format == "md":
        source_text = read_utf8(ctx.input_path)
        if target == "html":
            body = markdown.markdown(source_text, output_format="html")
            if "<script" in body.lower():
                raise ConverterError("INVALID_INPUT", "Markdown that expands to script content is rejected.")
            destination = ctx.work_dir / "output.html"
            _write(destination, f"<!DOCTYPE html><html><head><meta charset=\"utf-8\"></head><body>\n{body}\n</body></html>")
            return ConvertResult(destination, "Basic Markdown only. Pandoc is used for other document formats when it is installed.")
        text = html_to_text(markdown.markdown(source_text))
    elif source_format in {"txt", "md", "html"} or text:
        if source_format == "txt":
            text = read_utf8(ctx.input_path)
    if target == "txt":
        destination = ctx.work_dir / "output.txt"
        _write(destination, text if text.endswith("\n") else text + "\n")
        return ConvertResult(destination, "Text is normalized to UTF-8.")
    if target == "md":
        destination = ctx.work_dir / "output.md"
        _write(destination, text if text.endswith("\n") else text + "\n")
        return ConvertResult(destination, "UTF-8 text copied into Markdown. No extra markup is invented.")
    if target == "html":
        destination = ctx.work_dir / "output.html"
        _write(
            destination,
            "<!DOCTYPE html><html><head><meta charset=\"utf-8\"></head><body><pre>"
            + html.escape(text)
            + "</pre></body></html>",
        )
        return ConvertResult(destination, "Text is escaped into HTML. The file is a download, not an executed page.")
    if target == "docx":
        document = Document()
        for line in text.splitlines() or [""]:
            document.add_paragraph(line)
        destination = ctx.work_dir / "output.docx"
        document.save(destination)
        return ConvertResult(destination, "Paragraphs are written into a new DOCX. Complex source layout is not reconstructed.")
    raise ConverterError("UNSUPPORTED_CONVERSION", "This document conversion is not implemented.")


def _with_input(fmt: str):
    def _convert(ctx: ConvertContext) -> ConvertResult:
        ctx.options = dict(ctx.options)
        ctx.options["_input_format"] = fmt
        return _convert_known(ctx, "")

    return _convert


def convert_with_pandoc(ctx: ConvertContext) -> ConvertResult:
    check_cancel(ctx)
    executable = ctx.capabilities.get("executables", {}).get("pandoc", "")
    if not executable:
        raise ConverterError("DEPENDENCY_MISSING", "Install Pandoc to enable this conversion.")
    source_format = PANDOC_FORMATS[ctx.options["_pandoc_from"]]
    target_format = PANDOC_FORMATS[ctx.output_format]
    extension = "md" if ctx.options["_pandoc_from"] == "md" else ctx.options["_pandoc_from"]
    source = ctx.work_dir / f"source.{extension}"
    shutil.copyfile(ctx.input_path, source)
    destination = ctx.work_dir / f"output.{ctx.output_format if ctx.output_format != 'txt' else 'txt'}"
    ctx.report("Running Pandoc", None)
    run_command(
        [executable, str(source), "-f", source_format, "-t", target_format, "-o", str(destination), "--sandbox"],
        timeout=ctx.timeout_sec,
        cwd=ctx.work_dir,
        cancel_event=ctx.cancel_event,
        item_id=ctx.item_id,
        processes=ctx.processes,
    )
    if not destination.exists() or destination.stat().st_size <= 0:
        raise ConverterError("OUTPUT_INVALID", "Pandoc did not produce a file.")
    return ConvertResult(destination, "Converted with Pandoc. Layout fidelity depends on the format pair.")


def convert_with_libreoffice(ctx: ConvertContext) -> ConvertResult:
    check_cancel(ctx)
    executable = ctx.capabilities.get("executables", {}).get("libreoffice", "")
    if not executable:
        raise ConverterError("DEPENDENCY_MISSING", "Install LibreOffice to enable this conversion.")
    source_ext = ctx.options["_libre_from"]
    target = ctx.output_format
    source = ctx.work_dir / f"source.{source_ext}"
    shutil.copyfile(ctx.input_path, source)
    out_dir = ctx.work_dir / "lo-out"
    profile = ctx.work_dir / "lo-profile"
    out_dir.mkdir()
    profile.mkdir()
    ctx.report("Running LibreOffice", None)
    run_command(
        [
            executable,
            "--headless",
            "--norestore",
            "--nolockcheck",
            "--nologo",
            f"-env:UserInstallation={profile.resolve().as_uri()}",
            "--convert-to",
            LIBRE_TARGETS[target],
            "--outdir",
            str(out_dir),
            str(source),
        ],
        timeout=ctx.timeout_sec,
        cwd=ctx.work_dir,
        cancel_event=ctx.cancel_event,
        item_id=ctx.item_id,
        processes=ctx.processes,
    )
    produced = list(out_dir.iterdir())
    files = [path for path in produced if path.is_file()]
    if len(files) != 1 or files[0].stat().st_size <= 0:
        raise ConverterError("OUTPUT_INVALID", "LibreOffice did not produce a usable file.")
    final = ctx.work_dir / f"output{files[0].suffix}"
    files[0].replace(final)
    return ConvertResult(final, "Converted with LibreOffice. Fonts, animations, and embedded media may change.")


def _validate_any(path: Path) -> None:
    if not path.exists() or path.stat().st_size <= 0:
        raise ConverterError("OUTPUT_INVALID", "The output file is empty.")
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        from converters.pdf_converter import validate_pdf

        validate_pdf(path)
    elif suffix == ".docx":
        validate_docx(path)
    elif suffix == ".xlsx":
        from converters.spreadsheet_converter import validate_table

        validate_table(path)
    elif suffix in {".odt", ".ods", ".odp", ".pptx", ".epub"}:
        try:
            with zipfile.ZipFile(path) as archive:
                if archive.testzip() is not None or not archive.namelist():
                    raise ConverterError("OUTPUT_INVALID", "The document container failed validation.")
        except ConverterError:
            raise
        except Exception as exc:
            raise ConverterError("OUTPUT_INVALID", "The document container could not be reopened.") from exc
    elif suffix in {".txt", ".md"}:
        validate_utf8_file(path)
    elif suffix in {".html", ".htm"}:
        validate_html(path)
    elif suffix == ".csv":
        if path.stat().st_size <= 0:
            raise ConverterError("OUTPUT_INVALID", "The CSV output is empty.")


def build_routes() -> list[ConversionRoute]:
    plain = [
        ("txt", "md", "Markdown", "UTF-8 text copied into a Markdown file."),
        ("txt", "html", "HTML", "Text is escaped into an HTML file and is not executed."),
        ("txt", "docx", "DOCX", "Each line becomes a DOCX paragraph."),
        ("md", "txt", "Text", "Basic Markdown is reduced to text."),
        ("md", "html", "HTML", "Basic Markdown becomes HTML without script tags."),
        ("html", "txt", "Text", "Visible text is extracted. Script and style contents are dropped."),
        ("docx", "txt", "Text", "Paragraph text only."),
        ("docx", "html", "HTML", "Paragraphs are escaped into HTML."),
    ]
    routes = []
    for source, target, label, notes in plain:
        validator = validate_docx if target == "docx" else validate_html if target == "html" else validate_utf8_file
        tools = ["python_docx"] if "docx" in {source, target} else []
        if "md" in {source, target}:
            tools.append("markdown")
        required = tuple(dict.fromkeys(tools))
        routes.append(
            ConversionRoute(
                id=f"document.{source}.{target}",
                category="document",
                input_format=source,
                output_format=target,
                label=label,
                converter=_with_input(source),
                required_tools=required,
                options=(),
                validate_output=validator,
                notes=notes,
            )
        )
    pandoc_pairs = [
        ("md", "docx"), ("md", "odt"), ("md", "rtf"), ("md", "epub"),
        ("html", "md"), ("html", "docx"),
        ("docx", "md"), ("docx", "odt"), ("docx", "epub"),
        ("odt", "docx"), ("odt", "md"),
        ("rtf", "docx"), ("rtf", "txt"),
        ("epub", "txt"), ("epub", "html"),
    ]
    for source, target in pandoc_pairs:
        def _pandoc(ctx: ConvertContext, source=source) -> ConvertResult:
            ctx.options = dict(ctx.options)
            ctx.options["_pandoc_from"] = source
            return convert_with_pandoc(ctx)

        routes.append(
            ConversionRoute(
                id=f"document.pandoc.{source}.{target}",
                category="document",
                input_format=source,
                output_format=target,
                label=target.upper(),
                converter=_pandoc,
                required_tools=("pandoc",),
                options=(),
                validate_output=_validate_any,
                notes="Pandoc conversion. Fidelity depends on the document. External resource access is sandboxed.",
            )
        )
    libre_pairs = [
        ("doc", "docx"), ("doc", "pdf"), ("doc", "txt"), ("doc", "odt"),
        ("docx", "pdf"), ("docx", "odt"),
        ("odt", "pdf"),
        ("rtf", "pdf"),
    ]
    for source, target in libre_pairs:
        def _libre(ctx: ConvertContext, source=source) -> ConvertResult:
            ctx.options = dict(ctx.options)
            ctx.options["_libre_from"] = source
            return convert_with_libreoffice(ctx)

        routes.append(
            ConversionRoute(
                id=f"document.libre.{source}.{target}",
                category="document",
                input_format=source,
                output_format=target,
                label=target.upper(),
                converter=_libre,
                required_tools=("libreoffice",),
                options=(),
                validate_output=_validate_any,
                notes="LibreOffice headless conversion with an isolated profile. Layout and fonts may change.",
            )
        )
    return routes
