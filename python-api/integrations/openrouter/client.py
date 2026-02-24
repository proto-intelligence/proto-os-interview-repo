"""
OpenRouter API client.

This module is the only place in the codebase that knows about the
OpenRouter HTTP API. Everything else depends on the LLMInterface
abstraction, not this client directly.

Usage::

    client = OpenRouterClient()          # reads OPENROUTER_API_KEY from env
    resp = await client.chat_completion(request)
"""
from __future__ import annotations

import json
import os
from typing import Any, AsyncIterator

import httpx

from .exceptions import (
    OpenRouterAPIError,
    OpenRouterAuthError,
    OpenRouterRateLimitError,
    OpenRouterTimeoutError,
)
from .models import (
    ChatCompletionChunk,
    ChatCompletionRequest,
    ChatCompletionResponse,
    CompletionRequest,
    CompletionResponse,
    CreditsResponse,
    GenerationResponse,
    ModelEndpointsResponse,
    ModelsResponse,
)
from src.utils.logger import get_logger

logger = get_logger()

_BASE_URL = "https://openrouter.ai/api/v1"
_DEFAULT_TIMEOUT = 60.0


class OpenRouterClient:
    """
    Async HTTP client for the OpenRouter API.

    Authentication is read from the ``OPENROUTER_API_KEY`` environment
    variable so the key is never hard-coded in source.

    All public methods raise typed :mod:`integrations.openrouter.exceptions`
    on failure so callers can handle provider errors without inspecting HTTP
    status codes.
    """

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str = _BASE_URL,
        timeout: float = _DEFAULT_TIMEOUT,
    ) -> None:
        self._api_key = api_key or os.environ.get("OPENROUTER_API_KEY", "")
        if not self._api_key:
            raise OpenRouterAuthError(
                "OPENROUTER_API_KEY is not set. "
                "Export the variable or pass api_key= explicitly."
            )
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://proto-os",   # optional but recommended
            "X-Title": "proto-os",
        }

    def _build_client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self._base_url,
            headers=self._headers(),
            timeout=self._timeout,
        )

    @staticmethod
    def _raise_for_status(response: httpx.Response) -> None:
        """Map HTTP error codes to typed exceptions."""
        if response.status_code == 401:
            raise OpenRouterAuthError("Invalid or missing API key.", status_code=401)
        if response.status_code == 429:
            raise OpenRouterRateLimitError("Rate limit exceeded.", status_code=429)
        if response.status_code >= 400:
            try:
                detail = response.json().get("error", {}).get("message", response.text)
            except Exception:
                detail = response.text
            raise OpenRouterAPIError(detail, status_code=response.status_code)

    # ------------------------------------------------------------------
    # Public API methods
    # ------------------------------------------------------------------

    async def completion(self, request: CompletionRequest) -> CompletionResponse:
        """
        Text completion via POST /completions.

        Args:
            request: Validated :class:`CompletionRequest` instance.

        Returns:
            :class:`CompletionResponse` with choices and usage.
        """
        try:
            async with self._build_client() as client:
                resp = await client.post(
                    "/completions",
                    content=request.model_dump_json(exclude_none=True),
                )
            self._raise_for_status(resp)
            return CompletionResponse.model_validate(resp.json())
        except (OpenRouterAuthError, OpenRouterRateLimitError, OpenRouterAPIError):
            raise
        except httpx.TimeoutException as exc:
            raise OpenRouterTimeoutError("Request timed out.") from exc
        except Exception as exc:
            logger.error("OpenRouter completion error: %s", exc, exc_info=True)
            raise OpenRouterAPIError(str(exc)) from exc

    async def chat_completion(
        self, request: ChatCompletionRequest
    ) -> ChatCompletionResponse:
        """
        Chat completion via POST /chat/completions (non-streaming).

        Args:
            request: Validated :class:`ChatCompletionRequest` instance.
                     ``stream`` must be ``False`` (use
                     :meth:`stream_chat_completion` for streaming).

        Returns:
            :class:`ChatCompletionResponse`.
        """
        try:
            payload = request.model_dump(exclude_none=True)
            payload["stream"] = False          # enforce non-streaming path

            async with self._build_client() as client:
                resp = await client.post(
                    "/chat/completions",
                    content=json.dumps(payload),
                )
            self._raise_for_status(resp)
            return ChatCompletionResponse.model_validate(resp.json())
        except (OpenRouterAuthError, OpenRouterRateLimitError, OpenRouterAPIError):
            raise
        except httpx.TimeoutException as exc:
            raise OpenRouterTimeoutError("Request timed out.") from exc
        except Exception as exc:
            logger.error("OpenRouter chat_completion error: %s", exc, exc_info=True)
            raise OpenRouterAPIError(str(exc)) from exc

    async def stream_chat_completion(
        self, request: ChatCompletionRequest
    ) -> AsyncIterator[ChatCompletionChunk]:
        """
        Streaming chat completion via POST /chat/completions (SSE).

        Yields :class:`ChatCompletionChunk` objects as they arrive.
        Skips ``[DONE]`` sentinel and malformed lines gracefully.

        Args:
            request: Validated :class:`ChatCompletionRequest` instance.

        Yields:
            :class:`ChatCompletionChunk` for each SSE event.
        """
        payload = request.model_dump(exclude_none=True)
        payload["stream"] = True

        try:
            async with self._build_client() as client:
                async with client.stream(
                    "POST",
                    "/chat/completions",
                    content=json.dumps(payload),
                ) as resp:
                    # On error, read the body first so _raise_for_status
                    # can access response.json()/response.text without
                    # raising httpx.ResponseNotRead.
                    if resp.status_code >= 400:
                        await resp.aread()
                    self._raise_for_status(resp)
                    async for line in resp.aiter_lines():
                        line = line.strip()
                        if not line or not line.startswith("data:"):
                            continue
                        data = line[len("data:"):].strip()
                        if data == "[DONE]":
                            break
                        try:
                            yield ChatCompletionChunk.model_validate(json.loads(data))
                        except Exception:
                            logger.warning("Could not parse SSE chunk: %s", data)
                            continue
        except (OpenRouterAuthError, OpenRouterRateLimitError, OpenRouterAPIError):
            raise
        except httpx.TimeoutException as exc:
            raise OpenRouterTimeoutError("Streaming request timed out.") from exc
        except Exception as exc:
            logger.error("OpenRouter stream error: %s", exc, exc_info=True)
            raise OpenRouterAPIError(str(exc)) from exc

    async def get_generation(self, generation_id: str) -> GenerationResponse:
        """
        Fetch generation metadata via GET /generation?id=<id>.

        Args:
            generation_id: The generation ID returned by a completion call.

        Returns:
            :class:`GenerationResponse` with cost and usage details.
        """
        try:
            async with self._build_client() as client:
                resp = await client.get("/generation", params={"id": generation_id})
            self._raise_for_status(resp)
            return GenerationResponse.model_validate(resp.json())
        except (OpenRouterAuthError, OpenRouterRateLimitError, OpenRouterAPIError):
            raise
        except httpx.TimeoutException as exc:
            raise OpenRouterTimeoutError("Request timed out.") from exc
        except Exception as exc:
            logger.error("OpenRouter get_generation error: %s", exc, exc_info=True)
            raise OpenRouterAPIError(str(exc)) from exc

    async def list_models(self) -> ModelsResponse:
        """
        List available models via GET /models.

        Returns:
            :class:`ModelsResponse` containing model metadata.
        """
        try:
            async with self._build_client() as client:
                resp = await client.get("/models")
            self._raise_for_status(resp)
            return ModelsResponse.model_validate(resp.json())
        except (OpenRouterAuthError, OpenRouterRateLimitError, OpenRouterAPIError):
            raise
        except httpx.TimeoutException as exc:
            raise OpenRouterTimeoutError("Request timed out.") from exc
        except Exception as exc:
            logger.error("OpenRouter list_models error: %s", exc, exc_info=True)
            raise OpenRouterAPIError(str(exc)) from exc

    async def list_model_endpoints(self, model_id: str) -> ModelEndpointsResponse:
        """
        List endpoints for a specific model via GET /models/<model_id>/endpoints.

        Args:
            model_id: The model identifier, e.g. ``"openai/gpt-4o"``.

        Returns:
            :class:`ModelEndpointsResponse`.
        """
        try:
            async with self._build_client() as client:
                resp = await client.get(f"/models/{model_id}/endpoints")
            self._raise_for_status(resp)
            return ModelEndpointsResponse.model_validate(resp.json())
        except (OpenRouterAuthError, OpenRouterRateLimitError, OpenRouterAPIError):
            raise
        except httpx.TimeoutException as exc:
            raise OpenRouterTimeoutError("Request timed out.") from exc
        except Exception as exc:
            logger.error("OpenRouter list_model_endpoints error: %s", exc, exc_info=True)
            raise OpenRouterAPIError(str(exc)) from exc

    async def get_credits(self) -> CreditsResponse:
        """
        Fetch account credit balance via GET /credits.

        Returns:
            :class:`CreditsResponse` with remaining credits.
        """
        try:
            async with self._build_client() as client:
                resp = await client.get("/credits")
            self._raise_for_status(resp)
            return CreditsResponse.model_validate(resp.json())
        except (OpenRouterAuthError, OpenRouterRateLimitError, OpenRouterAPIError):
            raise
        except httpx.TimeoutException as exc:
            raise OpenRouterTimeoutError("Request timed out.") from exc
        except Exception as exc:
            logger.error("OpenRouter get_credits error: %s", exc, exc_info=True)
            raise OpenRouterAPIError(str(exc)) from exc