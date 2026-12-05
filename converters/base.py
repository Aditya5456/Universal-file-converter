"""Shared conversion types, option validation, and errors."""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable


class CancelledError(Exception):
    """Raised when the user cancels a running conversion."""


class ConverterError(Exception):
    def __init__(self, code: str, message: str, details: str = "", retryable: bool = False):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details
        self.retryable = retryable


class UnsafePath(Exception):
    pass


@dataclass
class OptionField:
    name: str
    type: str
    label: str
    default: Any = None
    minimum: float | None = None
    maximum: float | None = None
    choices: tuple[str, ...] = ()
    help: str = ""
    max_length: int = 64

    def validate(self, value: Any) -> Any:
        if value is None:
            value = self.default
        if self.type == "integer":
            if isinstance(value, bool) or not isinstance(value, int):
                raise ConverterError("VALIDATION", f"{self.label} must be a whole number.")
            if self.minimum is not None and value < self.minimum:
                raise ConverterError("VALIDATION", f"{self.label} must be at least {int(self.minimum)}.")
            if self.maximum is not None and value > self.maximum:
                raise ConverterError("VALIDATION", f"{self.label} must be at most {int(self.maximum)}.")
            return value
        if self.type == "number":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ConverterError("VALIDATION", f"{self.label} must be a number.")
            number = float(value)
            if self.minimum is not None and number < self.minimum:
                raise ConverterError("VALIDATION", f"{self.label} must be at least {self.minimum}.")
            if self.maximum is not None and number > self.maximum:
                raise ConverterError("VALIDATION", f"{self.label} must be at most {self.maximum}.")
            return number
        if self.type == "boolean":
            if not isinstance(value, bool):
                raise ConverterError("VALIDATION", f"{self.label} must be true or false.")
            return value
        if self.type == "enum":
            if not isinstance(value, str) or value not in self.choices:
                raise ConverterError("VALIDATION", f"{self.label} is not an allowed value.")
            return value
        if self.type == "color":
            if not isinstance(value, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
                raise ConverterError("VALIDATION", f"{self.label} must be a color like #FFFFFF.")
            return value.upper()
        if self.type == "string":
            if not isinstance(value, str):
                raise ConverterError("VALIDATION", f"{self.label} must be text.")
            if len(value) > self.max_length:
                raise ConverterError("VALIDATION", f"{self.label} is too long.")
            if "\x00" in value:
                raise ConverterError("VALIDATION", f"{self.label} contains an invalid character.")
            return value
        raise ConverterError("VALIDATION", f"Unknown option type for {self.label}.")

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "name": self.name,
            "type": self.type,
            "label": self.label,
            "default": self.default,
            "help": self.help,
        }
        if self.minimum is not None:
            payload["minimum"] = self.minimum
        if self.maximum is not None:
            payload["maximum"] = self.maximum
        if self.choices:
            payload["choices"] = list(self.choices)
        return payload


@dataclass
class ConvertResult:
    path: Path
    warning: str = ""


@dataclass
class ConvertContext:
    input_path: Path
    output_dir: Path
    work_dir: Path
    output_stem: str
    output_format: str
    options: dict[str, Any]
    timeout_sec: int
    limits: dict[str, Any]
    cancel_event: threading.Event
    report: Callable[[str, float | None], None]
    item_id: str
    capabilities: dict[str, Any] = field(default_factory=dict)
    processes: Any = None


Validator = Callable[[Path], None]
ConverterFn = Callable[[ConvertContext], ConvertResult]


@dataclass(frozen=True)
class ConversionRoute:
    id: str
    category: str
    input_format: str
    output_format: str
    label: str
    converter: ConverterFn
    required_tools: tuple[str, ...]
    options: tuple[OptionField, ...]
    validate_output: Validator
    notes: str
    blocker: str = ""

    def to_public(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "category": self.category,
            "input_format": self.input_format,
            "output_format": self.output_format,
            "label": self.label,
            "notes": self.notes,
            "options": [item.to_dict() for item in self.options],
            "enabled": True,
        }


def apply_options(route: ConversionRoute, raw: dict | None) -> dict[str, Any]:
    incoming = raw or {}
    if not isinstance(incoming, dict):
        raise ConverterError("VALIDATION", "Conversion settings must be an object.")
    known = {item.name for item in route.options}
    unknown = sorted(set(incoming) - known)
    if unknown:
        raise ConverterError("VALIDATION", "Unknown conversion setting.", details=unknown[0])
    # Never accept a client path.
    for key in incoming:
        if "path" in key.lower() or "dir" in key.lower():
            raise ConverterError("VALIDATION", "Filesystem paths are not accepted.")
    return {item.name: item.validate(incoming.get(item.name, item.default)) for item in route.options}


def check_cancel(ctx: ConvertContext) -> None:
    if ctx.cancel_event.is_set():
        raise CancelledError()
