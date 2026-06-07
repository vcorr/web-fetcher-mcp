from __future__ import annotations

import datetime
from contextlib import asynccontextmanager
from typing import Annotated

import fastmcp
from fastmcp import Context
from pydantic import Field

from .browser import browser_lifespan
from .errors import WebFetcherError, RenderFailedError, error_response
from .extract import auto_extract, _word_count
from .images import extract_images
from .metadata import extract_metadata
from .ssrf import validate_url
from .config import settings


@asynccontextmanager
async def _lifespan(server: fastmcp.FastMCP):
    async with browser_lifespan() as pool:
        yield {"browser": pool}


mcp = fastmcp.FastMCP(
    "web-fetcher",
    lifespan=_lifespan,
    instructions=(
        "Fetches a URL using a real headless Chromium browser (JavaScript executed), "
        "extracts the main content as clean Markdown with tables preserved, and returns "
        "structured metadata including title, Open Graph tags, JSON-LD, price/currency "
        "for product pages, and an image manifest. "
        "Use this instead of a plain HTTP fetch whenever: "
        "the page is a single-page application (SPA) or requires JS rendering; "
        "you need product listings, spec tables, or e-commerce data; "
        "a previous plain fetch returned empty or garbled content. "
        "Timeout default is 15 s; increase for slow SPAs (max 30 s)."
    ),
)


@mcp.tool(
    description=(
        "Render a URL in headless Chromium (JavaScript executed) and return the page "
        "content as clean Markdown with tables preserved, plus structured metadata "
        "(Open Graph, JSON-LD, price/currency), an image manifest, and extraction details. "
        "Use for SPAs, product listings, spec tables, JS-rendered pages, or any URL "
        "that returns empty or garbled content via a plain HTTP fetch."
    )
)
async def read_url(
    url: Annotated[str, Field(description="Absolute URL including scheme (https://)")],
    timeout_ms: Annotated[
        int,
        Field(
            default=15000,
            ge=1000,
            le=30000,
            description="Render timeout in milliseconds (default 15000, max 30000)",
        ),
    ] = 15000,
    ctx: Context = None,
) -> dict:
    timeout_ms = min(timeout_ms, 30000)

    try:
        validate_url(url)
    except WebFetcherError as exc:
        return error_response(exc)

    pool = ctx.lifespan_context.get("browser") if ctx else None
    if pool is None:
        return {"error_code": "server_error", "message": "Browser pool unavailable", "url": url}

    try:
        result = await pool.render_page(url, timeout_ms=timeout_ms)
    except WebFetcherError as exc:
        return error_response(exc)
    except Exception as exc:
        return error_response(RenderFailedError(str(exc), url=url))

    raw_html = result.html
    metadata = extract_metadata(raw_html)
    markdown, extraction = auto_extract(raw_html)
    images = extract_images(raw_html, result.url)

    truncated = False
    words = markdown.split()
    if len(words) > settings.max_markdown_words:
        markdown = " ".join(words[:settings.max_markdown_words])
        truncated = True

    return {
        "url": result.url,
        "title": result.title,
        "metadata": metadata.model_dump(),
        "markdown": markdown,
        "word_count": _word_count(markdown),
        "images": [i.model_dump() for i in images],
        "rendered_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "extraction": extraction,
        "truncated": truncated,
    }
