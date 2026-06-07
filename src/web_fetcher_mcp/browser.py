from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import AsyncGenerator

from playwright.async_api import async_playwright, Browser, Page, TimeoutError as PWTimeout

from .errors import RenderTimeoutError, EmptyBodyError, BotBlockedError, RenderFailedError
from .ssrf import validate_url

_SETTLE_MS = 1500
_CONTENT_SELECTORS = "main, article, [role=main], #content, .content"

_BOT_BLOCK_MARKERS = [
    "cf-browser-verification",
    "cf_clearance",
    "Ray ID",
    "Checking your browser",
    "Enable JavaScript and cookies",
    "captcha",
    "CAPTCHA",
    "Access denied",
    "403 Forbidden",
]


@dataclass
class RenderResult:
    html: str
    url: str
    title: str


class BrowserPool:
    def __init__(self) -> None:
        self._playwright = None
        self._browser: Browser | None = None

    async def start(self) -> None:
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )

    async def stop(self) -> None:
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()

    async def render_page(self, url: str, timeout_ms: int = 15000) -> RenderResult:
        assert self._browser is not None, "Browser not started"

        # SSRF + scheme validation before any network activity
        validate_url(url)  # raises SchemeError or SSRFError on failure

        context = await self._browser.new_context(
            ignore_https_errors=True,
            user_agent=(
                "Mozilla/5.0 (X11; Linux x86_64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
        )
        page: Page = await context.new_page()
        try:
            try:
                response = await page.goto(
                    url, wait_until="domcontentloaded", timeout=timeout_ms
                )
            except PWTimeout as exc:
                raise RenderTimeoutError(
                    f"Page did not load within {timeout_ms}ms", url=url
                ) from exc
            except Exception as exc:
                raise RenderFailedError(str(exc), url=url) from exc

            # Check HTTP-level bot blocks
            if response and response.status in (403, 429):
                raise BotBlockedError(
                    f"HTTP {response.status} — likely bot detection", url=url
                )

            try:
                await page.wait_for_selector(
                    _CONTENT_SELECTORS,
                    timeout=min(timeout_ms // 3, 5000),
                )
            except PWTimeout:
                pass

            await asyncio.sleep(_SETTLE_MS / 1000)

            html = await page.content()
            final_url = page.url
            title = await page.title()
        finally:
            await context.close()

        # Detect bot-block patterns in rendered HTML
        for marker in _BOT_BLOCK_MARKERS:
            if marker in html:
                raise BotBlockedError(
                    f"Bot detection marker found in page: '{marker}'", url=url
                )

        if len(html.strip()) < 200:
            raise EmptyBodyError("Rendered page body is empty", url=url)

        return RenderResult(html=html, url=final_url, title=title)


@asynccontextmanager
async def browser_lifespan() -> AsyncGenerator[BrowserPool, None]:
    pool = BrowserPool()
    await pool.start()
    try:
        yield pool
    finally:
        await pool.stop()
