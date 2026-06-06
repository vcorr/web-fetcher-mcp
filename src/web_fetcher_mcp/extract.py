from __future__ import annotations

import re

from bs4 import BeautifulSoup
import trafilatura
from markdownify import markdownify

# Words below this in readable pass trigger fallback consideration
FALLBACK_WORD_THRESHOLD = 50

_BOILERPLATE_TAGS = ["nav", "footer", "aside", "header", "script", "style", "noscript"]


def extract_readable(html: str) -> str:
    result = trafilatura.extract(
        html,
        include_tables=True,
        output_format="markdown",
        include_comments=False,
        include_links=False,
    )
    return result or ""


def extract_fallback(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    for tag in soup.find_all(_BOILERPLATE_TAGS):
        tag.decompose()
    cleaned_html = str(soup)
    return markdownify(cleaned_html, heading_style="ATX", strip=["script", "style"])


def _word_count(text: str) -> int:
    return len(text.split())


def _html_has_table(html: str) -> bool:
    return bool(BeautifulSoup(html, "lxml").find("table"))


def _markdown_has_table(md: str) -> bool:
    return "|" in md


def auto_extract(html: str) -> tuple[str, str]:
    """Return (markdown, extraction_mode) where mode is 'readable' or 'fallback_full'."""
    readable = extract_readable(html)
    wc = _word_count(readable)

    use_fallback = wc < FALLBACK_WORD_THRESHOLD or (
        _html_has_table(html) and not _markdown_has_table(readable)
    )

    if use_fallback:
        return extract_fallback(html), "fallback_full"
    return readable, "readable"
