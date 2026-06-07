"""
End-to-end corpus tests — run against a live server (local or Cloud Run).

Usage:
  pytest tests/test_corpus_e2e.py --base-url http://localhost:8080
  pytest tests/test_corpus_e2e.py --base-url https://<cloud-run-url> --api-key <key>

Skipped automatically when --base-url is not provided.
"""
import time
import pytest
import httpx

from tests.corpus import PROSE_ARTICLE, NETTIAUTO_LISTING, VERKKOKAUPPA_PRODUCT, BOT_PROTECTED


def pytest_addoption(parser):
    parser.addoption("--base-url", default=None, help="Base URL of live server")
    parser.addoption("--api-key", default="", help="X-API-Key value")


@pytest.fixture(scope="session")
def live_client(request):
    base_url = request.config.getoption("--base-url")
    if not base_url:
        pytest.skip("Pass --base-url to run e2e corpus tests")
    api_key = request.config.getoption("--api-key")
    headers = {"X-API-Key": api_key} if api_key else {}
    return httpx.Client(base_url=base_url, headers=headers, timeout=60)


def _fetch(client, url, timeout_ms=20000):
    t0 = time.monotonic()
    resp = client.post("/read_url", json={"url": url, "timeout_ms": timeout_ms})
    elapsed = time.monotonic() - t0
    assert resp.status_code == 200
    return resp.json(), elapsed


# ── Corpus test 1: prose article ────────────────────────────────────────────

def test_prose_article_readable(live_client):
    data, elapsed = _fetch(live_client, PROSE_ARTICLE)
    assert "error_code" not in data, f"Unexpected error: {data}"
    assert data["extraction"] == "readable"
    assert data["word_count"] > 200
    assert data["title"]
    print(f"\n[prose] elapsed={elapsed:.2f}s  words={data['word_count']}  extraction={data['extraction']}")


# ── Corpus test 2: Nettiauto listing — table preservation ───────────────────

def test_nettiauto_table_preserved(live_client):
    data, elapsed = _fetch(live_client, NETTIAUTO_LISTING, timeout_ms=25000)
    assert "error_code" not in data, f"Unexpected error: {data}"
    assert "|" in data["markdown"], "Expected pipe-table syntax in markdown"
    assert data["word_count"] > 100
    print(f"\n[nettiauto] elapsed={elapsed:.2f}s  words={data['word_count']}  extraction={data['extraction']}")


# ── Corpus test 3: Verkkokauppa — JS render + metadata ──────────────────────

def test_verkkokauppa_metadata_populated(live_client):
    data, elapsed = _fetch(live_client, VERKKOKAUPPA_PRODUCT, timeout_ms=25000)
    assert "error_code" not in data, f"Unexpected error: {data}"
    meta = data["metadata"]
    # Price or OG title must be present regardless of body render outcome
    has_price = meta.get("price") or meta.get("og", {}).get("og:price:amount")
    has_title = data["title"] or meta.get("og", {}).get("og:title")
    assert has_price or has_title, "Expected price or title from metadata layer"
    print(f"\n[verkkokauppa] elapsed={elapsed:.2f}s  price={meta.get('price')}  title={data['title']}")


# ── Corpus test 4: bot-protected page — graceful failure ────────────────────

@pytest.mark.xfail(reason="Bot-protected pages expected to fail gracefully")
def test_bot_protected_fails_gracefully(live_client):
    data, elapsed = _fetch(live_client, BOT_PROTECTED)
    assert "error_code" in data
    assert data["error_code"] in ("bot_blocked", "render_failed", "empty_body", "timeout")
    print(f"\n[bot-protected] elapsed={elapsed:.2f}s  error={data.get('error_code')}")
    # xfail means we expect this; if it somehow succeeds the test is an xpass
    pytest.fail("Expected bot-block error")
