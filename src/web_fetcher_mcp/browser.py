from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import AsyncGenerator

from playwright.async_api import async_playwright, Browser, Page, TimeoutError as PWTimeout

# Settle delay after domcontentloaded + selector wait
_SETTLE_MS = 1500
_CONTENT_SELECTORS = "main, article, [role=main], #content, .content"


@dataclass
class RenderResult:
    html: str
    url: str       # final URL after redirects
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
        context = await self._browser.new_context(
            ignore_https_errors=True,
            user_agent=(
                "Mozilla/5.0 (X11; Linux x86_64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            )
        )
        page: Page = await context.new_page()
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)

            # Try waiting for meaningful content; ignore if selector not found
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

        return RenderResult(html=html, url=final_url, title=title)


@asynccontextmanager
async def browser_lifespan() -> AsyncGenerator[BrowserPool, None]:
    pool = BrowserPool()
    await pool.start()
    try:
        yield pool
    finally:
        await pool.stop()
