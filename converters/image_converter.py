"""Raster conversions through Pillow. Metadata is stripped unless the user opts in."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

from PIL import Image, ImageOps

from converters.base import (
    ConversionRoute,
    ConverterError,
    ConvertContext,
    ConvertResult,
    OptionField,
    check_cancel,
)

RASTER_FORMATS = ("png", "jpg", "webp", "bmp", "tiff", "gif", "ico")
EXTENSIONS = {"jpg": "jpg", "tiff": "tiff", "png": "png", "webp": "webp", "bmp": "bmp", "gif": "gif", "ico": "ico"}
PIL_NAMES = {"jpg": "JPEG", "jpeg": "JPEG", "png": "PNG", "webp": "WEBP", "bmp": "BMP", "tiff": "TIFF", "gif": "GIF", "ico": "ICO"}


def _resize(image: Image.Image, options: dict) -> Image.Image:
    width = int(options.get("width") or 0)
    height = int(options.get("height") or 0)
    if width == 0 and height == 0:
        return image
    if not options.get("keep_aspect", True):
        if width < 1 or height < 1:
            raise ConverterError("VALIDATION", "Width and height are both required when aspect ratio is not preserved.")
        return image.resize((width, height), Image.Resampling.LANCZOS)
    box_w = width or image.width
    box_h = height or image.height
    clone = image.copy()
    clone.thumbnail((box_w, box_h), Image.Resampling.LANCZOS)
    return clone


def _flatten(image: Image.Image, background: str) -> Image.Image:
    rgba = image.convert("RGBA")
    red = int(background[1:3], 16)
    green = int(background[3:5], 16)
    blue = int(background[5:7], 16)
    canvas = Image.new("RGB", rgba.size, (red, green, blue))
    canvas.paste(rgba, mask=rgba.getchannel("A"))
    return canvas


def _has_alpha(image: Image.Image) -> bool:
    if image.mode in {"RGBA", "LA"}:
        return True
    return image.mode == "P" and "transparency" in image.info


def _prepare(image: Image.Image, target: str, options: dict) -> tuple[Image.Image, bool]:
    prepared = _resize(image, options)
    flattened = False
    if target in {"jpg", "bmp"}:
        if _has_alpha(prepared) or prepared.mode not in {"RGB", "L"}:
            if _has_alpha(prepared):
                prepared = _flatten(prepared, options.get("background", "#FFFFFF"))
                flattened = True
            else:
                prepared = prepared.convert("RGB")
    elif target == "gif":
        prepared = prepared.convert("RGBA")
    elif target == "ico":
        prepared = prepared.convert("RGBA")
        if max(prepared.size) > 256:
            prepared.thumbnail((256, 256), Image.Resampling.LANCZOS)
    elif target == "png":
        if prepared.mode not in {"RGB", "RGBA", "L", "LA", "P"}:
            prepared = prepared.convert("RGBA")
    elif target == "webp":
        if prepared.mode not in {"RGB", "RGBA"}:
            prepared = prepared.convert("RGBA" if _has_alpha(prepared) else "RGB")
    elif target == "tiff":
        if prepared.mode == "P":
            prepared = prepared.convert("RGBA" if _has_alpha(prepared) else "RGB")
    if prepared.width < 1 or prepared.height < 1:
        raise ConverterError("OUTPUT_INVALID", "The resized image has no pixels.")
    return prepared, flattened


def _exif_for(image: Image.Image, options: dict):
    if options.get("strip_metadata", True):
        return None
    exif = image.getexif()
    for key in (0x8825, 34853):
        if key in exif:
            del exif[key]
    exif[0x0112] = 1
    return exif


def _save_one(image: Image.Image, path: Path, target: str, options: dict, exif_source: Image.Image) -> bool:
    prepared, flattened = _prepare(image, target, options)
    pixels = prepared.width * prepared.height
    limit = int(options.get("_pixel_limit") or 40_000_000)
    if pixels > limit:
        raise ConverterError("LIMIT_EXCEEDED", "The image exceeds the pixel limit.")
    exif = _exif_for(exif_source, options)
    save_kwargs = {}
    if target == "jpg":
        save_kwargs.update(quality=int(options.get("quality", 85)), optimize=True)
        if exif is not None:
            save_kwargs["exif"] = exif
        prepared.save(path, format="JPEG", **save_kwargs)
    elif target == "webp":
        save_kwargs.update(quality=int(options.get("quality", 85)), method=4)
        if exif is not None:
            save_kwargs["exif"] = exif
        prepared.save(path, format="WEBP", **save_kwargs)
    elif target == "png":
        prepared.save(path, format="PNG", optimize=True)
    elif target == "bmp":
        prepared.save(path, format="BMP")
    elif target == "gif":
        prepared.convert("P", palette=Image.Palette.ADAPTIVE).save(path, format="GIF")
    elif target == "tiff":
        prepared.save(path, format="TIFF")
    elif target == "ico":
        prepared.save(path, format="ICO")
    else:
        raise ConverterError("UNSUPPORTED_CONVERSION", "This image output is not implemented.")
    return flattened


def _load_frames(path: Path, pixel_limit: int) -> tuple[list[Image.Image], list[int]]:
    frames: list[Image.Image] = []
    durations: list[int] = []
    with Image.open(path) as image:
        if image.width * image.height > pixel_limit:
            raise ConverterError("LIMIT_EXCEEDED", "The image exceeds the pixel limit.")
        count = int(getattr(image, "n_frames", 1) or 1)
        if count > 200:
            raise ConverterError("LIMIT_EXCEEDED", "This image has too many frames or pages.")
        if count == 1:
            single = ImageOps.exif_transpose(image)
            frame = single.copy()
            if frame.width * frame.height > pixel_limit:
                raise ConverterError("LIMIT_EXCEEDED", "The image exceeds the pixel limit.")
            frames.append(frame)
            durations.append(int(image.info.get("duration") or 100))
        else:
            for index in range(count):
                image.seek(index)
                frame = image.copy()
                if frame.width * frame.height > pixel_limit:
                    raise ConverterError("LIMIT_EXCEEDED", "The image exceeds the pixel limit.")
                frames.append(frame)
                durations.append(int(image.info.get("duration") or 100))
    if not frames:
        raise ConverterError("INVALID_INPUT", "The image could not be read.")
    return frames, durations


def _zip_frames(frames: list[Path], destination: Path) -> Path:
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for frame_path in frames:
            archive.write(frame_path, arcname=frame_path.name)
    return destination


def convert_image(ctx: ConvertContext) -> ConvertResult:
    check_cancel(ctx)
    ctx.report("Reading image", None)
    pixel_limit = int(ctx.limits.get("max_image_pixels", 40_000_000))
    options = dict(ctx.options)
    options["_pixel_limit"] = pixel_limit
    try:
        frames, durations = _load_frames(ctx.input_path, pixel_limit)
    except Image.DecompressionBombError as exc:
        raise ConverterError("LIMIT_EXCEEDED", "The image exceeds the pixel limit.") from exc
    except ConverterError:
        raise
    except Exception as exc:
        raise ConverterError("INVALID_INPUT", "The image could not be read.") from exc
    target = ctx.output_format
    extension = EXTENSIONS[target]
    warning = ""
    check_cancel(ctx)
    ctx.report("Converting image", None)
    if len(frames) > 1 and target == "gif":
        prepared = []
        for frame in frames:
            image, flattened = _prepare(frame, "gif", options)
            prepared.append(image.convert("RGBA"))
            warning = warning or ("Transparency was flattened onto the background color." if flattened else "")
        destination = ctx.work_dir / f"output.{extension}"
        head, *rest = prepared
        head.save(destination, format="GIF", save_all=True, append_images=rest, duration=durations, loop=0, disposal=2)
        return ConvertResult(destination, warning)
    if len(frames) > 1 and target == "tiff":
        prepared = []
        for frame in frames:
            image, flattened = _prepare(frame, "tiff", options)
            prepared.append(image)
            if flattened:
                warning = "Transparency was flattened onto the background color."
        destination = ctx.work_dir / "output.tiff"
        head, *rest = prepared
        head.save(destination, format="TIFF", save_all=True, append_images=rest)
        return ConvertResult(destination, warning)
    if len(frames) > 1:
        frame_paths = []
        for index, frame in enumerate(frames, start=1):
            check_cancel(ctx)
            frame_path = ctx.work_dir / f"frame-{index:03d}.{extension}"
            flattened = _save_one(frame, frame_path, target, options, frame)
            if flattened:
                warning = "Transparency was flattened onto the background color."
            frame_paths.append(frame_path)
        archive_path = ctx.work_dir / "output.zip"
        _zip_frames(frame_paths, archive_path)
        note = "Every frame was exported. Nothing was dropped."
        return ConvertResult(archive_path, " ".join(part for part in (warning, note) if part))
    destination = ctx.work_dir / f"output.{extension}"
    flattened = _save_one(frames[0], destination, target, options, frames[0])
    if flattened:
        warning = "Transparency was flattened onto the background color."
    return ConvertResult(destination, warning)


def validate_image(path: Path) -> None:
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as archive:
            members = [info for info in archive.infolist() if not info.is_dir()]
            if not members:
                raise ConverterError("OUTPUT_INVALID", "The frame archive is empty.")
            for info in members:
                payload = archive.read(info)
                with Image.open(io.BytesIO(payload)) as image:
                    image.load()
                    if image.width < 1 or image.height < 1:
                        raise ConverterError("OUTPUT_INVALID", "A frame in the archive is empty.")
        return
    try:
        with Image.open(path) as image:
            image.load()
            detected = (image.format or "").upper()
            if image.width < 1 or image.height < 1:
                raise ConverterError("OUTPUT_INVALID", "The output image is empty.")
    except ConverterError:
        raise
    except Exception as exc:
        raise ConverterError("OUTPUT_INVALID", "The output image could not be reopened.") from exc
    expected = PIL_NAMES.get(path.suffix.lower().lstrip("."), "")
    if expected and detected != expected:
        raise ConverterError("OUTPUT_INVALID", "The output image format did not match the requested format.")


def _image_options(target: str) -> tuple[OptionField, ...]:
    fields = [
        OptionField("width", "integer", "Max width", 0, 0, 8000, help="0 keeps the original width."),
        OptionField("height", "integer", "Max height", 0, 0, 8000, help="0 keeps the original height."),
        OptionField("keep_aspect", "boolean", "Preserve aspect ratio", True),
        OptionField("strip_metadata", "boolean", "Remove metadata", True, help="GPS metadata is never copied."),
    ]
    if target in {"jpg", "webp"}:
        fields.append(OptionField("quality", "integer", "Quality", 85, 1, 100))
    if target in {"jpg", "bmp"}:
        fields.append(OptionField("background", "color", "Background", "#FFFFFF", help="Used when transparency is flattened."))
    return tuple(fields)


def _notes(source: str, target: str) -> str:
    if source == target and target in {"jpg", "webp"}:
        return "Recompresses the image. This does not add detail that was already discarded."
    if target == "jpg":
        return "Converts to JPEG. Transparency is flattened onto the background color. Metadata is removed by default."
    if source == "gif" and target != "gif":
        return "A multi-frame GIF is exported as one image per frame inside a ZIP. A single-frame GIF becomes one image."
    if source == "tiff" and target not in {"tiff"}:
        return "A multi-page TIFF is exported as one image per page inside a ZIP. A single-page TIFF becomes one image."
    return "Raster conversion. Metadata is removed by default, and EXIF orientation is applied to the pixels."


def build_routes() -> list[ConversionRoute]:
    routes: list[ConversionRoute] = []
    for source in RASTER_FORMATS:
        for target in RASTER_FORMATS:
            if source == target and target not in {"jpg", "webp"}:
                continue
            routes.append(
                ConversionRoute(
                    id=f"image.{source}.{target}",
                    category="image",
                    input_format=source,
                    output_format=target,
                    label=target.upper() if target != "jpg" else "JPEG",
                    converter=convert_image,
                    required_tools=("pillow",),
                    options=_image_options(target),
                    validate_output=validate_image,
                    notes=_notes(source, target),
                )
            )
    return routes
