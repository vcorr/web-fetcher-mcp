from __future__ import annotations

import json
from typing import Any

from bs4 import BeautifulSoup

from .schema import MetadataDict


def extract_metadata(raw_html: str) -> MetadataDict:
    soup = BeautifulSoup(raw_html, "lxml")

    og: dict[str, str] = {}
    for tag in soup.find_all("meta"):
        prop = tag.get("property", "") or tag.get("name", "")
        content = tag.get("content", "")
        if prop and content:
            og[prop] = content

    json_ld: list[dict[str, Any]] = []
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or "")
            if isinstance(data, list):
                json_ld.extend(data)
            else:
                json_ld.append(data)
        except (json.JSONDecodeError, TypeError):
            pass

    price: str | None = og.get("product:price:amount") or og.get("og:price:amount")
    currency: str | None = og.get("product:price:currency") or og.get("og:price:currency")

    if not price:
        for block in json_ld:
            price, currency = _extract_offer(block)
            if price:
                break

    return MetadataDict(og=og, json_ld=json_ld, price=price, currency=currency)


def _extract_offer(block: dict[str, Any]) -> tuple[str | None, str | None]:
    schema_type = block.get("@type", "")
    if schema_type == "Offer":
        return str(block.get("price", "") or ""), block.get("priceCurrency")
    if schema_type == "Product":
        offers = block.get("offers")
        if isinstance(offers, dict):
            return _extract_offer(offers)
        if isinstance(offers, list) and offers:
            return _extract_offer(offers[0])
    for value in block.values():
        if isinstance(value, dict):
            p, c = _extract_offer(value)
            if p:
                return p, c
    return None, None
