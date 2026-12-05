"""Presentation conversions through LibreOffice. Pandoc is not treated as a layout engine."""

from __future__ import annotations

from converters.base import ConversionRoute, ConvertContext, ConvertResult
from converters.document_converter import _validate_any, convert_with_libreoffice


def build_routes() -> list[ConversionRoute]:
    routes = []
    pairs = [("ppt", "pdf"), ("ppt", "pptx"), ("pptx", "pdf"), ("pptx", "odp"), ("odp", "pdf"), ("odp", "pptx")]
    for source, target in pairs:
        def _convert(ctx: ConvertContext, source=source) -> ConvertResult:
            ctx.options = dict(ctx.options)
            ctx.options["_libre_from"] = source
            return convert_with_libreoffice(ctx)

        routes.append(
            ConversionRoute(
                id=f"presentation.{source}.{target}",
                category="presentation",
                input_format=source,
                output_format=target,
                label=target.upper(),
                converter=_convert,
                required_tools=("libreoffice",),
                options=(),
                validate_output=_validate_any,
                notes="LibreOffice conversion with an isolated profile. Fonts, animations, transitions, and embedded media may change.",
            )
        )
    return routes
