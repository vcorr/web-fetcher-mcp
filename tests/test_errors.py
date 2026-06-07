"""Tests for structured error responses."""
import pytest
import httpx
from unittest.mock import AsyncMock, patch, MagicMock
from web_fetcher_mcp.app import app
from web_fetcher_mcp.errors import (
    SchemeError, SSRFError, RenderTimeoutError,
    EmptyBodyError, BotBlockedError,
)


@pytest.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def test_missing_url_returns_422(client):
    resp = await client.post("/read_url", json={})
    assert resp.status_code == 422


async def test_scheme_not_allowed(client):
    resp = await client.post("/read_url", json={"url": "ftp://example.com"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["error_code"] == "scheme_not_allowed"
    assert "ftp" in data["message"]


async def test_ssrf_blocked_direct_ip(client):
    resp = await client.post("/read_url", json={"url": "http://169.254.169.254/latest/meta-data/"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["error_code"] == "ssrf_blocked"


async def test_ssrf_blocked_private_range(client):
    resp = await client.post("/read_url", json={"url": "http://192.168.1.1/"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["error_code"] == "ssrf_blocked"


async def test_timeout_error_returns_structured(client):
    from web_fetcher_mcp.browser import BrowserPool
    from web_fetcher_mcp import mcp_server
    mock_pool = AsyncMock(spec=BrowserPool)
    mock_pool.render_page.side_effect = RenderTimeoutError("timed out", url="https://slow.example.com")

    with patch.object(mcp_server.mcp, "_lifespan_result", {"browser": mock_pool}):
        with patch("web_fetcher_mcp.app.validate_url", return_value="https://slow.example.com"):
            resp = await client.post("/read_url", json={"url": "https://slow.example.com"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["error_code"] == "timeout"
    assert data["url"] == "https://slow.example.com"


async def test_bot_blocked_returns_structured(client):
    from web_fetcher_mcp.browser import BrowserPool
    from web_fetcher_mcp import mcp_server
    mock_pool = AsyncMock(spec=BrowserPool)
    mock_pool.render_page.side_effect = BotBlockedError("bot detected", url="https://protected.example.com")

    with patch.object(mcp_server.mcp, "_lifespan_result", {"browser": mock_pool}):
        with patch("web_fetcher_mcp.app.validate_url", return_value="https://protected.example.com"):
            resp = await client.post("/read_url", json={"url": "https://protected.example.com"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["error_code"] == "bot_blocked"


async def test_empty_body_returns_structured(client):
    from web_fetcher_mcp.browser import BrowserPool
    from web_fetcher_mcp import mcp_server
    mock_pool = AsyncMock(spec=BrowserPool)
    mock_pool.render_page.side_effect = EmptyBodyError("empty page", url="https://empty.example.com")

    with patch.object(mcp_server.mcp, "_lifespan_result", {"browser": mock_pool}):
        with patch("web_fetcher_mcp.app.validate_url", return_value="https://empty.example.com"):
            resp = await client.post("/read_url", json={"url": "https://empty.example.com"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["error_code"] == "empty_body"


async def test_health_endpoint(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
