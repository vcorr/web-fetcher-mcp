from __future__ import annotations

import datetime
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .browser import BrowserPool, browser_lifespan
from .errors import WebFetcherError, error_response
from .ssrf import validate_url
from .extract import auto_extract, _word_count
from .images import extract_images
from .metadata import extract_metadata
from .schema import ReadUrlResponse

MAX_MARKDOWN_WORDS = 50_000


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with browser_lifespan() as pool:
        app.state.browser = pool
        yield


app = FastAPI(title="web-fetcher-mcp", lifespan=lifespan)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/read_url")
async def read_url(request: Request):
    body = await request.json()
    url: str = body.get("url", "")
    timeout_ms: int = min(int(body.get("timeout_ms", 15000)), 30000)

    if not url:
        return JSONResponse(status_code=422, content={"detail": "url is required"})

    try:
        validate_url(url)
    except WebFetcherError as exc:
        return JSONResponse(status_code=200, content=error_response(exc))

    pool: BrowserPool = request.app.state.browser

    try:
        result = await pool.render_page(url, timeout_ms=timeout_ms)
    except WebFetcherError as exc:
        return JSONResponse(status_code=200, content=error_response(exc))
    except Exception as exc:
        from .errors import RenderFailedError
        return JSONResponse(
            status_code=200,
            content=error_response(RenderFailedError(str(exc), url=url)),
        )

    raw_html = result.html
    metadata = extract_metadata(raw_html)
    markdown, extraction = auto_extract(raw_html)
    images = extract_images(raw_html, result.url)

    truncated = False
    words = markdown.split()
    if len(words) > MAX_MARKDOWN_WORDS:
        markdown = " ".join(words[:MAX_MARKDOWN_WORDS])
        truncated = True

    return ReadUrlResponse(
        url=result.url,
        title=result.title,
        metadata=metadata,
        markdown=markdown,
        word_count=_word_count(markdown),
        images=images,
        rendered_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        extraction=extraction,
        truncated=truncated,
    )
