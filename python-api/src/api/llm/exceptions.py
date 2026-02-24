"""
Exception handlers for LLM-related errors.

Registered on the FastAPI app in main.py so that typed OpenRouter
exceptions are mapped to clean HTTP responses rather than raw 500s.
"""
from fastapi import Request
from fastapi.responses import JSONResponse

from integrations.openrouter.exceptions import (
    OpenRouterAPIError,
    OpenRouterAuthError,
    OpenRouterModelError,
    OpenRouterRateLimitError,
    OpenRouterTimeoutError,
)


async def openrouter_auth_error_handler(request: Request, exc: OpenRouterAuthError) -> JSONResponse:
    return JSONResponse(status_code=401, content={"detail": str(exc)})


async def openrouter_rate_limit_handler(request: Request, exc: OpenRouterRateLimitError) -> JSONResponse:
    return JSONResponse(status_code=429, content={"detail": str(exc)})


async def openrouter_model_error_handler(request: Request, exc: OpenRouterModelError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": str(exc)})


async def openrouter_timeout_handler(request: Request, exc: OpenRouterTimeoutError) -> JSONResponse:
    return JSONResponse(status_code=504, content={"detail": str(exc)})


async def openrouter_api_error_handler(request: Request, exc: OpenRouterAPIError) -> JSONResponse:
    """
    Catch-all for provider API errors.
    Preserves the upstream status code when available so callers can
    distinguish e.g. 400 (bad request to provider) from 500 (provider crash).
    """
    status_code = exc.status_code or 502
    return JSONResponse(status_code=status_code, content={"detail": str(exc)})