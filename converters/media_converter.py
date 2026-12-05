"""FFmpeg audio and video routes. A route is enabled only when its encoder exists."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from backend.app.core.config import get_settings
from converters.base import ConversionRoute, ConverterError, ConvertContext, ConvertResult, OptionField, check_cancel
from converters.capabilities import _which
from converters.proc import run_command

BITRATE = OptionField("bitrate", "enum", "Bitrate", "192k", choices=("96k", "128k", "160k", "192k", "256k", "320k"))
SAMPLE_RATE = OptionField("sample_rate", "enum", "Sample rate", "keep", choices=("keep", "22050", "44100", "48000"), help="Higher than the source is rejected.")
CHANNELS = OptionField("channels", "enum", "Channels", "keep", choices=("keep", "1", "2"))
TRIM_START = OptionField("trim_start", "number", "Trim start (seconds)", 0, 0, 86400)
TRIM_END = OptionField("trim_end", "number", "Trim end (seconds)", 0, 0, 86400, help="0 keeps the original end.")
PRESET = OptionField("preset", "enum", "Quality preset", "balanced", choices=("fast", "balanced", "high"))
RESOLUTION = OptionField("resolution", "enum", "Resolution", "original", choices=("original", "1080", "720", "480"), help="Upscaling is not offered.")
KEEP_AUDIO = OptionField("keep_audio", "boolean", "Keep audio", True)

AUDIO_ENCODERS = {
    "mp3": ("libmp3lame", "libshine"),
    "wav": ("pcm_s16le",),
    "flac": ("flac",),
    "ogg": ("libvorbis",),
    "aac": ("aac",),
    "m4a": ("aac",),
}
AUDIO_DECODERS = {
    "mp3": ("mp3",),
    "wav": ("pcm_s16le", "pcm_s24le", "pcm_s32le", "pcm_f32le", "pcm_u8"),
    "flac": ("flac",),
    "ogg": ("vorbis",),
    "aac": ("aac",),
    "m4a": ("aac",),
}
VIDEO_ENCODERS = {
    "mp4": ("libx264",),
    "mkv": ("libx264",),
    "mov": ("libx264",),
    "webm": ("libvpx-vp9", "libvpx"),
    "avi": ("mpeg4",),
    "wmv": ("wmv2", "msmpeg4v3"),
}
VIDEO_AUDIO = {
    "mp4": ("aac",),
    "mkv": ("aac",),
    "mov": ("aac",),
    "webm": ("libopus", "libvorbis"),
    "avi": ("libmp3lame", "libshine"),
    "wmv": ("wmav2",),
}
VIDEO_DECODERS = {
    "mp4": ("h264",),
    "mov": ("h264",),
    "mkv": ("h264",),
    "webm": ("vp9", "vp8"),
    "avi": ("mpeg4",),
    "wmv": ("wmv3", "wmv2"),
}
CRF = {"fast": ("veryfast", "28"), "balanced": ("medium", "23"), "high": ("slow", "18")}


def _pick(available: list[str], names: tuple[str, ...]) -> str:
    for name in names:
        if name in available:
            return name
    raise ConverterError("DEPENDENCY_MISSING", "The required codec is not available in FFmpeg.")


def _ffprobe_with_exe(executable: str, path: Path, timeout_sec: int) -> dict:
    completed = subprocess.run(
        [executable, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
        capture_output=True,
        timeout=min(timeout_sec, 30),
        shell=False,
        check=False,
        stdin=subprocess.DEVNULL,
    )
    if completed.returncode != 0:
        raise ConverterError("OUTPUT_INVALID", "ffprobe could not read the media file.")
    return json.loads(completed.stdout.decode("utf-8", "replace") or "{}")


def _ffprobe(ctx: ConvertContext, path: Path) -> dict:
    executable = ctx.capabilities.get("executables", {}).get("ffprobe", "")
    if not executable:
        raise ConverterError("DEPENDENCY_MISSING", "ffprobe is not available.")
    return _ffprobe_with_exe(executable, path, ctx.timeout_sec)


def validate_media(path: Path, ctx: ConvertContext | None = None) -> None:
    if not path.exists() or path.stat().st_size <= 0:
        raise ConverterError("OUTPUT_INVALID", "The media output is empty.")
    if ctx is not None:
        info = _ffprobe(ctx, path)
    else:
        ffprobe_exe = _which(get_settings().ffprobe_path, ["ffprobe"])
        if not ffprobe_exe:
            return
        info = _ffprobe_with_exe(ffprobe_exe, path, 30)
    streams = info.get("streams") or []
    if not streams:
        raise ConverterError("OUTPUT_INVALID", "The media output has no streams.")
    duration = float((info.get("format") or {}).get("duration") or 0)
    if duration <= 0:
        raise ConverterError("OUTPUT_INVALID", "The media output has no duration.")


def _progress_tick(progress_file: Path, duration: float, report) -> None:
    if not progress_file.exists() or duration <= 0:
        report("Converting media", None)
        return
    text = progress_file.read_text(encoding="utf-8", errors="replace")
    latest = None
    for line in text.splitlines():
        if line.startswith("out_time_ms="):
            try:
                latest = int(line.split("=", 1)[1]) / 1_000_000
            except ValueError:
                continue
    if latest is None:
        report("Converting media", None)
        return
    report("Converting media", max(0.0, min(99.0, (latest / duration) * 100)))


def convert_audio(ctx: ConvertContext) -> ConvertResult:
    check_cancel(ctx)
    ffmpeg = ctx.capabilities.get("executables", {}).get("ffmpeg", "")
    if not ffmpeg:
        raise ConverterError("DEPENDENCY_MISSING", "Install FFmpeg to enable this conversion.")
    info = _ffprobe(ctx, ctx.input_path)
    audio_streams = [stream for stream in info.get("streams", []) if stream.get("codec_type") == "audio"]
    if not audio_streams:
        raise ConverterError("INVALID_INPUT", "No audio stream was found.")
    source_rate = int(audio_streams[0].get("sample_rate") or 0)
    duration = float((info.get("format") or {}).get("duration") or 0)
    requested_rate = ctx.options.get("sample_rate", "keep")
    if requested_rate != "keep" and source_rate and int(requested_rate) > source_rate:
        raise ConverterError("VALIDATION", "Refusing to upsample. Choose the original sample rate or a lower one. A higher rate does not restore lost detail.")
    encoder = _pick(ctx.capabilities.get("encoders", []), AUDIO_ENCODERS[ctx.output_format])
    destination = ctx.work_dir / f"output.{ctx.output_format}"
    progress = ctx.work_dir / "progress.txt"
    args = [ffmpeg, "-y", "-i", str(ctx.input_path)]
    start = float(ctx.options.get("trim_start") or 0)
    end = float(ctx.options.get("trim_end") or 0)
    if start:
        args.extend(["-ss", str(start)])
    if end:
        if end <= start:
            raise ConverterError("VALIDATION", "Trim end must be after trim start.")
        args.extend(["-t", str(end - start)])
    args.extend(["-vn", "-c:a", encoder])
    if ctx.output_format in {"mp3", "aac", "m4a", "ogg"} and encoder not in {"flac", "pcm_s16le"}:
        args.extend(["-b:a", ctx.options.get("bitrate", "192k")])
    if requested_rate != "keep":
        args.extend(["-ar", requested_rate])
    if ctx.options.get("channels", "keep") != "keep":
        args.extend(["-ac", ctx.options["channels"]])
    if ctx.output_format == "m4a":
        args.extend(["-f", "ipod"])
    args.extend(["-progress", str(progress), "-nostats", str(destination)])
    ctx.report("Converting audio", None)

    def _tick():
        _progress_tick(progress, duration, ctx.report)

    run_command(args, timeout=ctx.timeout_sec, cwd=ctx.work_dir, cancel_event=ctx.cancel_event, item_id=ctx.item_id, processes=ctx.processes, on_tick=_tick)
    validate_media(destination, ctx)
    note = "Lossy-to-lossless conversion does not restore audio that was discarded." if ctx.output_format in {"wav", "flac"} else "Audio was re-encoded. Quality cannot exceed the source."
    return ConvertResult(destination, note)


def convert_video(ctx: ConvertContext) -> ConvertResult:
    check_cancel(ctx)
    ffmpeg = ctx.capabilities.get("executables", {}).get("ffmpeg", "")
    if not ffmpeg:
        raise ConverterError("DEPENDENCY_MISSING", "Install FFmpeg to enable this conversion.")
    info = _ffprobe(ctx, ctx.input_path)
    streams = info.get("streams") or []
    video_streams = [stream for stream in streams if stream.get("codec_type") == "video"]
    audio_streams = [stream for stream in streams if stream.get("codec_type") == "audio"]
    if not video_streams:
        raise ConverterError("INVALID_INPUT", "No video stream was found.")
    duration = float((info.get("format") or {}).get("duration") or 0)
    height = int(video_streams[0].get("height") or 0)
    video_encoder = _pick(ctx.capabilities.get("encoders", []), VIDEO_ENCODERS[ctx.output_format])
    preset_name, crf = CRF[ctx.options.get("preset", "balanced")]
    destination = ctx.work_dir / f"output.{ctx.output_format}"
    progress = ctx.work_dir / "progress.txt"
    args = [ffmpeg, "-y", "-i", str(ctx.input_path), "-map_metadata", "0"]
    # honor rotation metadata instead of leaving a sideways display matrix unapplied
    filters = []
    target_height = ctx.options.get("resolution", "original")
    if target_height != "original":
        wanted = int(target_height)
        if height and wanted >= height:
            pass
        else:
            filters.append(f"scale=-2:{wanted}")
    if filters:
        args.extend(["-vf", ",".join(filters)])
    args.extend(["-c:v", video_encoder])
    if video_encoder == "libx264":
        args.extend(["-preset", preset_name, "-crf", crf, "-pix_fmt", "yuv420p"])
    elif video_encoder in {"libvpx-vp9", "libvpx"}:
        args.extend(["-b:v", "0", "-crf", crf])
    else:
        args.extend(["-q:v", "5"])
    if ctx.options.get("keep_audio", True) and audio_streams:
        audio_encoder = _pick(ctx.capabilities.get("encoders", []), VIDEO_AUDIO[ctx.output_format])
        args.extend(["-c:a", audio_encoder, "-b:a", "160k"])
    else:
        args.append("-an")
    if ctx.output_format == "webm":
        args.extend(["-f", "webm"])
    args.extend(["-progress", str(progress), "-nostats", str(destination)])
    ctx.report("Converting video", None)

    def _tick():
        _progress_tick(progress, duration, ctx.report)

    run_command(args, timeout=ctx.timeout_sec, cwd=ctx.work_dir, cancel_event=ctx.cancel_event, item_id=ctx.item_id, processes=ctx.processes, on_tick=_tick)
    validate_media(destination, ctx)
    return ConvertResult(destination, "Video was re-encoded. The file is not upscaled, and a higher preset does not recover lost detail.")


def _audio_requirements(source: str, target: str) -> tuple[str, ...]:
    encoders = "|".join(AUDIO_ENCODERS[target])
    decoders = "|".join(AUDIO_DECODERS[source])
    return ("ffmpeg", "ffprobe", f"encoder:{encoders}", f"decoder:{decoders}")


def _video_requirements(source: str, target: str) -> tuple[str, ...]:
    venc = "|".join(VIDEO_ENCODERS[target])
    aenc = "|".join(VIDEO_AUDIO[target])
    decoders = "|".join(VIDEO_DECODERS[source])
    return ("ffmpeg", "ffprobe", f"encoder:{venc}", f"encoder:{aenc}", f"decoder:{decoders}")


def build_audio_routes() -> list[ConversionRoute]:
    formats = ("mp3", "wav", "flac", "ogg", "aac", "m4a")
    routes = []
    for source in formats:
        for target in formats:
            if source == target:
                continue
            routes.append(
                ConversionRoute(
                    id=f"audio.{source}.{target}",
                    category="audio",
                    input_format=source,
                    output_format=target,
                    label=target.upper(),
                    converter=convert_audio,
                    required_tools=_audio_requirements(source, target),
                    options=(BITRATE, SAMPLE_RATE, CHANNELS, TRIM_START, TRIM_END),
                    validate_output=lambda path: validate_media(path),
                    notes="Re-encoded with FFmpeg. A lossless output does not recover quality lost in a lossy source.",
                )
            )
    return routes


def build_video_routes() -> list[ConversionRoute]:
    formats = ("mp4", "avi", "mov", "mkv", "webm", "wmv")
    routes = []
    for source in formats:
        for target in formats:
            if source == target:
                continue
            routes.append(
                ConversionRoute(
                    id=f"video.{source}.{target}",
                    category="video",
                    input_format=source,
                    output_format=target,
                    label=target.upper(),
                    converter=convert_video,
                    required_tools=_video_requirements(source, target),
                    options=(PRESET, RESOLUTION, KEEP_AUDIO),
                    validate_output=lambda path: validate_media(path),
                    notes="Re-encoded with FFmpeg. Audio is kept when the container has an available encoder. Upscaling is not applied.",
                )
            )
    return routes
