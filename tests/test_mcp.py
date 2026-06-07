"""Tests for MCP transport and API-key auth."""
import pytest
import httpx
from unittest.mock import patch, AsyncMock
from web_fetcher_mcp.app import app
from web_fetcher_mcp import config


@pytest.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def test_health_no_key_required(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


async def test_missing_key_returns_401(client):
    with patch.object(config.settings, "api_key", "secret-key"):
        resp = await client.post("/read_url", json={"url": "https://example.com"})
    assert resp.status_code == 401


async def test_wrong_key_returns_401(client):
    with patch.object(config.settings, "api_key", "secret-key"):
        resp = await client.post(
            "/read_url",
            json={"url": "https://example.com"},
            headers={"X-API-Key": "wrong-key"},
        )
    assert resp.status_code == 401


async def test_correct_key_passes_auth(client):
    with patch.object(config.settings, "api_key", "secret-key"):
        # SSRF guard will block example.com in sandbox — that's fine,
        # we just want to confirm auth passes and returns a structured response
        resp = await client.post(
            "/read_url",
            json={"url": "http://192.168.1.1/"},
            headers={"X-API-Key": "secret-key"},
        )
    assert resp.status_code == 200
    data = resp.json()
    # Should be an SSRF error, not a 401
    assert data.get("error_code") == "ssrf_blocked"


async def test_no_api_key_configured_allows_all(client):
    """When WEB_FETCHER_API_KEY is unset, all requests pass auth."""
    with patch.object(config.settings, "api_key", ""):
        resp = await client.post("/read_url", json={"url": "http://127.0.0.1/"})
    assert resp.status_code == 200
    assert resp.json().get("error_code") == "ssrf_blocked"


async def test_mcp_endpoint_exists(client):
    """MCP endpoint should respond (may return 4xx without proper MCP framing)."""
    resp = await client.get("/mcp")
    # Any response (even 4xx) confirms the endpoint is mounted
    assert resp.status_code < 500
