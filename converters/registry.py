"""Central conversion route registry and capability-aware lookup."""

from __future__ import annotations

from functools import lru_cache

from converters.archive_converter import build_routes as build_archive_routes
from converters.base import ConversionRoute
from converters.capabilities import route_blocker
from converters.document_converter import build_routes as build_document_routes
from converters.image_converter import build_routes as build_image_routes
from converters.media_converter import build_audio_routes, build_video_routes
from converters.pdf_converter import build_routes as build_pdf_routes
from converters.presentation_converter import build_routes as build_presentation_routes
from converters.spreadsheet_converter import build_routes as build_spreadsheet_routes

CATEGORY_ORDER = (
    "image",
    "pdf",
    "document",
    "spreadsheet",
    "presentation",
    "audio",
    "video",
    "archive",
)

CATEGORY_LABELS = {
    "image": "Images",
    "pdf": "PDF",
    "document": "Documents",
    "spreadsheet": "Spreadsheets",
    "presentation": "Presentations",
    "audio": "Audio",
    "video": "Video",
    "archive": "Archives",
}


@lru_cache(maxsize=1)
def all_routes() -> tuple[ConversionRoute, ...]:
    routes: list[ConversionRoute] = []
    routes.extend(build_image_routes())
    routes.extend(build_pdf_routes())
    routes.extend(build_document_routes())
    routes.extend(build_spreadsheet_routes())
    routes.extend(build_presentation_routes())
    routes.extend(build_audio_routes())
    routes.extend(build_video_routes())
    routes.extend(build_archive_routes())
    return tuple(routes)


def route_map() -> dict[str, ConversionRoute]:
    return {route.id: route for route in all_routes()}


def enabled_routes(snapshot: dict, *, category: str | None = None, input_format: str | None = None) -> list[ConversionRoute]:
    result: list[ConversionRoute] = []
    for route in all_routes():
        if category and route.category != category:
            continue
        if input_format is not None and route.input_format not in {input_format, "*"}:
            continue
        if route_blocker(route, snapshot):
            continue
        result.append(route)
    return result


def unavailable_routes(snapshot: dict, *, input_format: str | None = None) -> list[dict]:
    items: list[dict] = []
    for route in all_routes():
        if input_format is not None and route.input_format not in {input_format, "*"}:
            continue
        reason = route_blocker(route, snapshot)
        if reason:
            items.append(
                {
                    "id": route.id,
                    "category": route.category,
                    "input_format": route.input_format,
                    "output_format": route.output_format,
                    "label": route.label,
                    "reason": reason,
                    "enabled": False,
                }
            )
    return items


def find_route(input_format: str, output_format: str, snapshot: dict | None = None) -> ConversionRoute | None:
    """Resolve an exact input->output route first, falling back to wildcard '*' routes."""
    exact: ConversionRoute | None = None
    wildcard: ConversionRoute | None = None
    for route in all_routes():
        if route.output_format != output_format:
            continue
        if route.input_format == input_format:
            exact = route
            break
        if route.input_format == "*" and wildcard is None:
            wildcard = route
    chosen = exact or wildcard
    if chosen is None:
        return None
    if snapshot is not None and route_blocker(chosen, snapshot):
        return None
    return chosen


def public_route_catalog(snapshot: dict, *, category: str | None = None) -> dict:
    routes = enabled_routes(snapshot, category=category)
    grouped: dict[str, list[dict]] = {key: [] for key in CATEGORY_ORDER}
    for route in routes:
        grouped.setdefault(route.category, []).append(route.to_public())
    categories = [
        {
            "id": cat,
            "label": CATEGORY_LABELS.get(cat, cat.title()),
            "routes": grouped[cat],
        }
        for cat in CATEGORY_ORDER
        if grouped.get(cat)
    ]
    return {
        "routes": [route.to_public() for route in routes],
        "categories": categories,
        "unavailable_count": len(unavailable_routes(snapshot)),
    }
