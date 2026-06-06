from __future__ import annotations

from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .schema import ImageItem

_MIN_DIMENSION = 50


def extract_images(rendered_html: str, base_url: str) -> list[ImageItem]:
    soup = BeautifulSoup(rendered_html, "lxml")
    results: list[ImageItem] = []

    for img in soup.find_all("img"):
        src = img.get("src", "").strip()
        if not src or src.startswith("data:"):
            continue

        width = _int_attr(img.get("width"))
        height = _int_attr(img.get("height"))
        if width is not None and width < _MIN_DIMENSION:
            continue
        if height is not None and height < _MIN_DIMENSION:
            continue

        absolute_url = urljoin(base_url, src)
        alt = img.get("alt", "").strip()
        results.append(ImageItem(url=absolute_url, alt=alt))

    return results


def _int_attr(value: str | None) -> int | None:
    if value is None:
        return None
    try:
        return int(str(value).split(".")[0])
    except (ValueError, TypeError):
        return None
