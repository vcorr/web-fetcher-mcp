from __future__ import annotations


class WebFetcherError(Exception):
    error_code: str = "error"

    def __init__(self, message: str, url: str = "") -> None:
        super().__init__(message)
        self.url = url


class SchemeError(WebFetcherError):
    error_code = "scheme_not_allowed"


class SSRFError(WebFetcherError):
    error_code = "ssrf_blocked"


class RenderTimeoutError(WebFetcherError):
    error_code = "timeout"


class EmptyBodyError(WebFetcherError):
    error_code = "empty_body"


class BotBlockedError(WebFetcherError):
    error_code = "bot_blocked"


class RenderFailedError(WebFetcherError):
    error_code = "render_failed"


def error_response(exc: WebFetcherError) -> dict:
    return {
        "error_code": exc.error_code,
        "message": str(exc),
        "url": exc.url,
    }
