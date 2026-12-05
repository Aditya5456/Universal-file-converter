"""Pydantic API request and response schemas."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: str = ""
    retryable: bool = False


class ErrorEnvelope(BaseModel):
    error: ErrorDetail


class JobItemTarget(BaseModel):
    file_index: int = Field(..., ge=0)
    output_format: str = Field(..., min_length=1, max_length=16)
    options: dict[str, Any] = Field(default_factory=dict)


class JobMetadataPayload(BaseModel):
    targets: list[JobItemTarget] = Field(..., min_length=1, max_length=20)


class SettingsUpdate(BaseModel):
    theme: str | None = Field(default=None, pattern="^(system|light|dark)$")
    output_retention_hours: int | None = Field(default=None, ge=1, le=168)
    default_options: dict[str, dict[str, Any]] | None = None
