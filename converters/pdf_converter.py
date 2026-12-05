"""PDF text extraction, page rasterization, and simple PDF creation."""

from __future__ import annotations

import io
import textwrap
import zipfile
from pathlib import Path

import pymupdf
from PIL import Image, ImageOps

from converters.base import (
    ConversionRoute,
    ConverterError,
    ConvertContext,
    ConvertResult,
    OptionField,
    check_cancel,
)
from converters.image_converter import validate_image

PAGE_RANGE = OptionField(
    "page_range",
    "string",
    "Page range",
    "",
    help="Examples: 1-3 or 2. Leave empty for every page.",
    max_length=80,
)
DPI = OptionField("dpi", "integer", "DPI", 72, 36, 200)
QUALITY = OptionField("quality", "integer", "JPEG quality", 85, 1, 100)
PASSWORD = OptionField("password", "string", "PDF password", "", help="Used only for this conversion. It is not saved.", max_length=128)


def parse_page_range(spec: str, count: int, limit: int) -> list[int]:
    if count < 1:
        raise ConverterError("INVALID_INPUT", "The PDF has no pages.")
    if count > limit and not spec.strip():
        raise ConverterError(
            "LIMIT_EXCEEDED",
            f"This PDF has {count} pages. Enter a page range of at most {limit} pages.",
        )
    if not spec.strip():
        chosen = list(range(count))
    else:
        chosen = []
        for part in spec.split(","):
            piece = part.strip()
            if not piece:
                continue
            if "-" in piece:
                start_text, end_text = piece.split("-", 1)
                try:
                    start = int(start_text)
                    end = int(end_text)
                except ValueError as exc:
                    raise ConverterError("VALIDATION", "Page range must look like 1-3 or 2.") from exc
                if start < 1 or end > count or start > end:
                    raise ConverterError("VALIDATION", "Page range is outside the PDF.")
                chosen.extend(range(start - 1, end))
            else:
                try:
                    page = int(piece)
                except ValueError as exc:
                    raise ConverterError("VALIDATION", "Page range must look like 1-3 or 2.") from exc
                if page < 1 or page > count:
                    raise ConverterError("VALIDATION", "Page range is outside the PDF.")
                chosen.append(page - 1)
        deduped = []
        for page in chosen:
            if page not in deduped:
                deduped.append(page)
        chosen = deduped
    if not chosen:
        raise ConverterError("VALIDATION", "Select at least one page.")
    if len(chosen) > limit:
        raise ConverterError("LIMIT_EXCEEDED", f"Select at most {limit} pages.")
    return chosen


def open_pdf(path: Path, password: str) -> pymupdf.Document:
    try:
        document = pymupdf.open(path)
    except Exception as exc:
        raise ConverterError("INVALID_INPUT", "The PDF could not be opened.") from exc
    if document.is_encrypted or document.needs_pass:
        if not password or not document.authenticate(password):
            document.close()
            raise ConverterError("ENCRYPTED_PDF", "This PDF is encrypted. Enter the correct password to continue.")
    return document


def validate_pdf(path: Path) -> None:
    document = pymupdf.open(path)
    try:
        if document.is_encrypted or document.page_count < 1:
            raise ConverterError("OUTPUT_INVALID", "The PDF output could not be validated.")
        _ = document[0].rect
    finally:
        document.close()


def validate_text(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    if "--- Page " not in text:
        raise ConverterError("OUTPUT_INVALID", "The text output is missing page markers.")


def convert_pdf_text(ctx: ConvertContext) -> ConvertResult:
    check_cancel(ctx)
    ctx.report("Opening PDF", None)
    document = open_pdf(ctx.input_path, ctx.options.get("password", ""))
    try:
        pages = parse_page_range(ctx.options.get("page_range", ""), document.page_count, int(ctx.limits["max_pdf_pages"]))
        chunks = []
        for number in pages:
            check_cancel(ctx)
            chunks.append(f"--- Page {number + 1} ---\n{document[number].get_text().strip()}")
        payload = "\n\n".join(chunks).strip() + "\n"
        destination = ctx.work_dir / "output.txt"
        destination.write_text(payload, encoding="utf-8")
        return ConvertResult(destination, "Scanned pages can produce little or no text. OCR is not included.")
    finally:
        document.close()


def convert_pdf_images(ctx: ConvertContext) -> ConvertResult:
    check_cancel(ctx)
    ctx.report("Opening PDF", None)
    target = "jpg" if ctx.output_format == "jpg" else "png"
    document = open_pdf(ctx.input_path, ctx.options.get("password", ""))
    try:
        pages = parse_page_range(ctx.options.get("page_range", ""), document.page_count, int(ctx.limits["max_pdf_pages"]))
        dpi = int(ctx.options.get("dpi", 72))
        if dpi > int(ctx.limits["max_pdf_dpi"]):
            raise ConverterError("VALIDATION", "DPI is above the configured limit.")
        written: list[Path] = []
        for index, number in enumerate(pages, start=1):
            check_cancel(ctx)
            ctx.report(f"Rendering page {index} of {len(pages)}", None)
            pixmap = document[number].get_pixmap(dpi=dpi, alpha=target == "png")
            if pixmap.width * pixmap.height > int(ctx.limits["max_image_pixels"]):
                raise ConverterError("LIMIT_EXCEEDED", "A rendered page exceeds the pixel limit. Lower the DPI.")
            frame_path = ctx.work_dir / f"page-{number + 1:03d}.{target}"
            if target == "jpg":
                mode = "RGBA" if pixmap.alpha else "RGB"
                image = Image.frombytes(mode, (pixmap.width, pixmap.height), pixmap.samples)
                image.convert("RGB").save(frame_path, format="JPEG", quality=int(ctx.options.get("quality", 85)))
            else:
                pixmap.save(frame_path)
            written.append(frame_path)
        if len(written) == 1:
            return ConvertResult(written[0])
        archive_path = ctx.work_dir / "output.zip"
        with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for frame_path in written:
                archive.write(frame_path, arcname=frame_path.name)
        return ConvertResult(archive_path, "Multiple pages were packed into a ZIP. No page in the selected range was skipped.")
    finally:
        document.close()


def convert_text_to_pdf(ctx: ConvertContext) -> ConvertResult:
    check_cancel(ctx)
    ctx.report("Creating PDF", None)
    text = ctx.input_path.read_text(encoding="utf-8")
    document = pymupdf.open()
    try:
        page = document.new_page()
        y = 72
        for raw_line in text.splitlines() or [""]:
            wrapped = textwrap.wrap(raw_line, width=90, break_long_words=True, break_on_hyphens=False) or [""]
            for line in wrapped:
                if y > 780:
                    page = document.new_page()
                    y = 72
                page.insert_text((72, y), line, fontsize=11)
                y += 14
        if document.page_count < 1:
            document.new_page()
        destination = ctx.work_dir / "output.pdf"
        document.save(destination)
        return ConvertResult(destination, "Text is placed on pages. Original fonts and layout are not preserved.")
    finally:
        document.close()


def convert_image_to_pdf(ctx: ConvertContext) -> ConvertResult:
    check_cancel(ctx)
    ctx.report("Creating PDF", None)
    pixel_limit = int(ctx.limits.get("max_image_pixels", 40_000_000))
    with Image.open(ctx.input_path) as image:
        if image.width * image.height > pixel_limit:
            raise ConverterError("LIMIT_EXCEEDED", "The image exceeds the pixel limit.")
        count = int(getattr(image, "n_frames", 1) or 1)
        if count > int(ctx.limits["max_pdf_pages"]):
            raise ConverterError("LIMIT_EXCEEDED", "This image has too many frames to place in a PDF.")
        if count == 1:
            image = ImageOps.exif_transpose(image)
        document = pymupdf.open()
        try:
            for index in range(count):
                check_cancel(ctx)
                image.seek(index)
                frame = image.convert("RGB")
                if frame.width * frame.height > pixel_limit:
                    raise ConverterError("LIMIT_EXCEEDED", "The image exceeds the pixel limit.")
                buffer = io.BytesIO()
                frame.save(buffer, format="PNG")
                width = float(frame.width)
                height = float(frame.height)
                if width > 14400 or height > 14400:
                    scale = min(14400.0 / width, 14400.0 / height)
                    width *= scale
                    height *= scale
                page = document.new_page(width=width, height=height)
                page.insert_image(page.rect, stream=buffer.getvalue())
            destination = ctx.work_dir / "output.pdf"
            document.save(destination)
            warning = ""
            if count > 1:
                warning = "Each frame or page became one PDF page."
            return ConvertResult(destination, warning)
        finally:
            document.close()


def build_routes() -> list[ConversionRoute]:
    routes = [
        ConversionRoute(
            id="pdf.pdf.txt",
            category="pdf",
            input_format="pdf",
            output_format="txt",
            label="Text",
            converter=convert_pdf_text,
            required_tools=("pymupdf",),
            options=(PAGE_RANGE, PASSWORD),
            validate_output=validate_text,
            notes="Extracts embedded text and marks page boundaries. Scanned PDFs are not OCR'd.",
        ),
        ConversionRoute(
            id="pdf.pdf.png",
            category="pdf",
            input_format="pdf",
            output_format="png",
            label="PNG pages",
            converter=convert_pdf_images,
            required_tools=("pymupdf", "pillow"),
            options=(PAGE_RANGE, DPI, PASSWORD),
            validate_output=validate_image,
            notes="Renders selected pages to PNG. More than one page downloads as a ZIP.",
        ),
        ConversionRoute(
            id="pdf.pdf.jpg",
            category="pdf",
            input_format="pdf",
            output_format="jpg",
            label="JPEG pages",
            converter=convert_pdf_images,
            required_tools=("pymupdf", "pillow"),
            options=(PAGE_RANGE, DPI, QUALITY, PASSWORD),
            validate_output=validate_image,
            notes="Renders selected pages to JPEG. More than one page downloads as a ZIP.",
        ),
        ConversionRoute(
            id="pdf.txt.pdf",
            category="pdf",
            input_format="txt",
            output_format="pdf",
            label="PDF",
            converter=convert_text_to_pdf,
            required_tools=("pymupdf",),
            options=(),
            validate_output=validate_pdf,
            notes="Places UTF-8 text onto PDF pages. It does not reproduce a word-processor layout.",
        ),
    ]
    for source in ("png", "jpg", "webp", "bmp", "tiff", "gif", "ico"):
        routes.append(
            ConversionRoute(
                id=f"pdf.{source}.pdf",
                category="pdf",
                input_format=source,
                output_format="pdf",
                label="PDF",
                converter=convert_image_to_pdf,
                required_tools=("pymupdf", "pillow"),
                options=(),
                validate_output=validate_pdf,
                notes="Places each image frame on its own PDF page.",
            )
        )
    return routes
