from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

from .errors import SSRFError, SchemeError

_BLOCKED_NETWORKS = [
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("169.254.0.0/16"),      # link-local / cloud metadata
    ipaddress.ip_network("fe80::/10"),            # IPv6 link-local
    ipaddress.ip_network("10.0.0.0/8"),           # RFC 1918
    ipaddress.ip_network("172.16.0.0/12"),        # RFC 1918
    ipaddress.ip_network("192.168.0.0/16"),       # RFC 1918
    ipaddress.ip_network("fc00::/7"),             # IPv6 unique-local
    ipaddress.ip_network("0.0.0.0/8"),
    ipaddress.ip_network("100.64.0.0/10"),        # CGNAT
]

_ALLOWED_SCHEMES = {"http", "https"}


def validate_url(url: str) -> str:
    """Validate URL against SSRF and scheme rules.

    Resolves hostname to IP, validates the *resolved* IP (not the hostname)
    against the blocklist to prevent DNS rebinding attacks.

    Returns the URL unchanged if valid; raises SchemeError or SSRFError otherwise.
    """
    parsed = urlparse(url)

    if parsed.scheme.lower() not in _ALLOWED_SCHEMES:
        raise SchemeError(f"Scheme '{parsed.scheme}' is not allowed; use http or https")

    hostname = parsed.hostname
    if not hostname:
        raise SSRFError("URL has no hostname")

    try:
        results = socket.getaddrinfo(hostname, None)
    except socket.gaierror as exc:
        raise SSRFError(f"DNS resolution failed for '{hostname}': {exc}") from exc

    for _family, _type, _proto, _canonname, sockaddr in results:
        ip_str = sockaddr[0]
        try:
            ip = ipaddress.ip_address(ip_str)
        except ValueError:
            continue
        for blocked in _BLOCKED_NETWORKS:
            if ip in blocked:
                raise SSRFError(
                    f"URL resolves to blocked IP {ip_str} "
                    f"(matched {blocked}); private/internal addresses are not allowed"
                )

    return url
