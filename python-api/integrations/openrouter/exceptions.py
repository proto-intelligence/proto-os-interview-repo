"""
OpenRouter-specific exceptions.
Typed errors allow upstream code to catch and handle provider failures
without leaking HTTP implementation details.
"""


class OpenRouterError(Exception):
    """Base exception for all OpenRouter errors."""

    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


class OpenRouterAuthError(OpenRouterError):
    """Raised when authentication fails (401)."""


class OpenRouterRateLimitError(OpenRouterError):
    """Raised when rate limit is exceeded (429)."""


class OpenRouterModelError(OpenRouterError):
    """Raised when the requested model is unavailable or invalid."""


class OpenRouterAPIError(OpenRouterError):
    """Raised for generic API-level errors (4xx/5xx)."""


class OpenRouterTimeoutError(OpenRouterError):
    """Raised when a request times out."""
