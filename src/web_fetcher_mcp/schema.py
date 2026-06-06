from __future__ import annotations

from typing import Any
from pydantic import BaseModel


class ImageItem(BaseModel):
    url: str
    alt: str


class MetadataDict(BaseModel):
    og: dict[str, str] = {}
    json_ld: list[dict[str, Any]] = []
    price: str | None = None
    currency: str | None = None


class ReadUrlResponse(BaseModel):
    url: str
    title: str
    metadata: MetadataDict
    markdown: str
    word_count: int
    images: list[ImageItem]
    rendered_at: str
    extraction: str  # "readable" | "fallback_full"
    truncated: bool


class ErrorResponse(BaseModel):
    error_code: str
    message: str
    url: str
