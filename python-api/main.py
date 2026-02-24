"""
Application entry point.

Wires the DI container, mounts all routers, and exposes the
``app`` object that Uvicorn / Railway runs.
"""
from __future__ import annotations
import uvicorn

from contextlib import asynccontextmanager

from fastapi import FastAPI

from integrations.openrouter.exceptions import (
    OpenRouterAPIError,
    OpenRouterAuthError,
    OpenRouterModelError,
    OpenRouterRateLimitError,
    OpenRouterTimeoutError,
)
from src.api.llm.exceptions import (
    openrouter_api_error_handler,
    openrouter_auth_error_handler,
    openrouter_model_error_handler,
    openrouter_rate_limit_handler,
    openrouter_timeout_handler,
)

from src.config.dependency_injection.container import Container
from src.api.llm.router import router as llm_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialise and tear down application-level resources."""
    container = Container()
    container.wire(modules=[
        "src.api.llm.router",
    ])
    app.state.container = container
    yield
    # Teardown (close DB connections etc.) goes here when needed


app = FastAPI(
    title="Proto OS",
    version="0.1.0",
    lifespan=lifespan,
    openapi_url="/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc"
)

app.add_exception_handler(OpenRouterAuthError, openrouter_auth_error_handler)
app.add_exception_handler(OpenRouterRateLimitError, openrouter_rate_limit_handler)
app.add_exception_handler(OpenRouterModelError, openrouter_model_error_handler)
app.add_exception_handler(OpenRouterTimeoutError, openrouter_timeout_handler)
app.add_exception_handler(OpenRouterAPIError, openrouter_api_error_handler)   # catch-all last


app.include_router(llm_router)


@app.get("/health", tags=["Health"])
async def health() -> dict:
    return {"status": "ok"}

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)