"""
OpenRouter implementation of :class:`LLMInterface`.

This is the only file that imports from ``integrations.openrouter``.
"""
from __future__ import annotations

from typing import Any, AsyncIterator

from integrations.openrouter.client import OpenRouterClient
from integrations.openrouter.exceptions import OpenRouterError
from integrations.openrouter.models import (
    ChatCompletionRequest,
    MessageParam,
)
from src.core.llm.interface import LLMInterface
from src.core.llm.schemas import ChatRequest, ChatResponse, StreamChunk
from src.utils.logger import get_logger

logger = get_logger()


class OpenRouterLLMService(LLMInterface):
    """
    Adapts :class:`OpenRouterClient` to the :class:`LLMInterface` contract.

    Args:
        client: Configured :class:`OpenRouterClient` instance (injected by DI).
    """

    def __init__(self, client: OpenRouterClient) -> None:
        self._client = client

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _build_request(request: ChatRequest, stream: bool) -> ChatCompletionRequest:
        response_format = None
        if request.response_schema:
            response_format = {
                "type": "json_schema",
                "json_schema": {
                    "name": "structured_output",
                    "schema": request.response_schema,
                    "strict": True,
                },
            }
        return ChatCompletionRequest(
            model=request.model,
            messages=[MessageParam(role=m.role, content=m.content) for m in request.messages],
            stream=stream,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            response_format=response_format,
            extra_body=request.extra or None,
        )

    # ------------------------------------------------------------------
    # LLMInterface implementation
    # ------------------------------------------------------------------

    async def chat(self, request: ChatRequest) -> ChatResponse:
        """Non-streaming chat completion."""
        try:
            or_request = self._build_request(request, stream=False)
            or_response = await self._client.chat_completion(or_request)
            choice = or_response.choices[0] if or_response.choices else None
            usage = or_response.usage
            return ChatResponse(
                id=or_response.id,
                model=or_response.model,
                content=choice.message.content if choice else "",
                finish_reason=choice.finish_reason if choice else None,
                prompt_tokens=usage.prompt_tokens if usage else 0,
                completion_tokens=usage.completion_tokens if usage else 0,
                total_tokens=usage.total_tokens if usage else 0,
                raw=or_response.model_dump(),
            )
        except OpenRouterError:
            raise
        except Exception as exc:
            logger.error("OpenRouterLLMService.chat failed: %s", exc, exc_info=True)
            raise

    async def stream(self, request: ChatRequest) -> AsyncIterator[StreamChunk]:
        """Streaming chat completion."""
        try:
            or_request = self._build_request(request, stream=True)
            last_chunk: StreamChunk | None = None

            async for chunk in self._client.stream_chat_completion(or_request):
                choice = chunk.choices[0] if chunk.choices else None
                delta = choice.delta.content or "" if choice else ""
                finish_reason = choice.finish_reason if choice else None
                last_chunk = StreamChunk(
                    id=chunk.id,
                    model=chunk.model,
                    delta=delta,
                    finish_reason=finish_reason,
                    is_final=False,
                )
                yield last_chunk

            if last_chunk is not None:
                yield StreamChunk(
                    id=last_chunk.id,
                    model=last_chunk.model,
                    delta="",
                    finish_reason=last_chunk.finish_reason,
                    is_final=True,
                )
        except OpenRouterError:
            raise
        except Exception as exc:
            logger.error("OpenRouterLLMService.stream failed: %s", exc, exc_info=True)
            raise

    async def list_models(self) -> list[dict[str, Any]]:
        """Return available models as plain dicts."""
        response = await self._client.list_models()
        return [m.model_dump() for m in response.data]

    async def list_model_endpoints(self, model_id: str) -> list[dict[str, Any]]:
        """Return available endpoints for a model as plain dicts."""
        response = await self._client.list_model_endpoints(model_id)
        
        # Safe access to endpoints list
        if response.data and response.data.endpoints:
            return [e.model_dump() for e in response.data.endpoints]  # ✅ iterate the endpoints list
        return []

    async def get_generation(self, generation_id: str) -> dict[str, Any]:
        """Return generation metadata as a plain dict."""
        response = await self._client.get_generation(generation_id)
        logger.info(f"generation response: {response}")
        return response.model_dump()

    async def get_credits(self) -> dict[str, Any]:
        """Return credit balance as a plain dict."""
        response = await self._client.get_credits()
        return response.model_dump()