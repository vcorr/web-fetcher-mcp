from __future__ import annotations

import datetime

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .auth import APIKeyMiddleware
from .errors import WebFetcherError, RenderFailedError, error_response
from .extract import auto_extract, _word_count
from .images import extract_images
from .metadata import extract_metadata
from .mcp_server import mcp
from .ssrf import validate_url
from .config import settings

# Build the MCP HTTP sub-app (Starlette app with its own lifespan)
_mcp_http_app = mcp.http_app(transport="streamable-http")

# FastAPI app shares the MCP lifespan so the browser pool starts once
app = FastAPI(title="web-fetcher-mcp", lifespan=_mcp_http_app.lifespan)
app.add_middleware(APIKeyMiddleware)

# Mount MCP at /mcp
app.mount("/mcp", _mcp_http_app)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/read_url")
async def read_url_rest(request: Request):
    """Direct REST endpoint for testing without an MCP client."""
    body = await request.json()
    url: str = body.get("url", "")
    timeout_ms: int = min(int(body.get("timeout_ms", 15000)), 30000)

    if not url:
        return JSONResponse(status_code=422, content={"detail": "url is required"})

    try:
        validate_url(url)
    except WebFetcherError as exc:
        return JSONResponse(status_code=200, content=error_response(exc))

    # Access browser pool from the MCP lifespan context
    pool = mcp._lifespan_result.get("browser") if mcp._lifespan_result else None
    if pool is None:
        return JSONResponse(
            status_code=503,
            content={"error_code": "server_error", "message": "Browser pool not ready"},
        )

    try:
        result = await pool.render_page(url, timeout_ms=timeout_ms)
    except WebFetcherError as exc:
        return JSONResponse(status_code=200, content=error_response(exc))
    except Exception as exc:
        return JSONResponse(
            status_code=200, content=error_response(RenderFailedError(str(exc), url=url))
        )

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
