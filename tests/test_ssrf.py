"""Unit tests for SSRF guard — no network required."""
import pytest
from unittest.mock import patch
from web_fetcher_mcp.ssrf import validate_url
from web_fetcher_mcp.errors import SSRFError, SchemeError


def test_file_scheme_raises():
    with pytest.raises(SchemeError):
        validate_url("file:///etc/passwd")


def test_ftp_scheme_raises():
    with pytest.raises(SchemeError):
        validate_url("ftp://example.com/file")


def test_no_scheme_raises():
    with pytest.raises(SchemeError):
        validate_url("example.com/path")


def test_private_ip_direct_raises():
    with pytest.raises(SSRFError):
        validate_url("http://192.168.1.1/admin")


def test_localhost_raises():
    with pytest.raises(SSRFError):
        validate_url("http://127.0.0.1/")


def test_cloud_metadata_raises():
    with pytest.raises(SSRFError):
        validate_url("http://169.254.169.254/latest/meta-data/")


def test_hostname_resolving_to_private_raises():
    """Simulate DNS rebinding: hostname resolves to a private IP."""
    import socket
    fake_result = [(socket.AF_INET, socket.SOCK_STREAM, 0, "", ("192.168.1.100", 0))]
    with patch("socket.getaddrinfo", return_value=fake_result):
        with pytest.raises(SSRFError):
            validate_url("https://totally-public-host.example.com/")


def test_public_url_passes():
    """A real public hostname should pass (uses actual DNS in test env)."""
    fake_result = [(__import__("socket").AF_INET, __import__("socket").SOCK_STREAM, 0, "", ("93.184.216.34", 0))]
    with patch("socket.getaddrinfo", return_value=fake_result):
        result = validate_url("https://example.com/")
    assert result == "https://example.com/"


def test_10_range_raises():
    with pytest.raises(SSRFError):
        validate_url("http://10.0.0.1/")


def test_172_16_range_raises():
    with pytest.raises(SSRFError):
        validate_url("http://172.16.0.1/")
