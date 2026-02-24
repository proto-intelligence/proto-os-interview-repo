"""
ChatCompletionConsumer

The single place that contains LLM interaction logic for both the HTTP
and WebSocket transports. Routers and WebSocket handlers delegate here;
they never call the LLMInterface directly.
"""
from __future__ import annotations

from typing import Any, AsyncIterator

from src.core.llm.interface import LLMInterface
from src.core.llm.schemas import ChatMessage, ChatRequest, ChatResponse, StreamChunk
from src.utils.logger import get_logger

logger = get_logger()


class ChatCompletionConsumer:
    """
    Orchestrates all LLM operations against an :class:`LLMInterface`.

    Args:
        llm: Any concrete implementation of :class:`LLMInterface`.
    """

    def __init__(self, llm: LLMInterface) -> None:
        self._llm = llm

    # ------------------------------------------------------------------
    # Core operations
    # ------------------------------------------------------------------

    async def complete(
        self,
        messages: list[dict[str, str]],
        model: str,
        temperature: float | None = None,
        max_tokens: int | None = None,
        response_schema: dict[str, Any] | None = None,
        extra: dict[str, Any] | None = None,
    ) -> ChatResponse:
        """Blocking chat completion."""
        request = ChatRequest(
            model=model,
            messages=[ChatMessage(**m) for m in messages],
            temperature=temperature,
            max_tokens=max_tokens,
            stream=False,
            response_schema=response_schema,
            extra=extra or {},
        )
        logger.debug("ChatCompletionConsumer.complete model=%s msgs=%d", model, len(messages))
        return await self._llm.chat(request)

    async def stream(
        self,
        messages: list[dict[str, str]],
        model: str,
        temperature: float | None = None,
        max_tokens: int | None = None,
        extra: dict[str, Any] | None = None,
    ) -> AsyncIterator[StreamChunk]:
        """Streaming chat completion."""
        request = ChatRequest(
            model=model,
            messages=[ChatMessage(**m) for m in messages],
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True,
            extra=extra or {},
        )
        logger.debug("ChatCompletionConsumer.stream model=%s msgs=%d", model, len(messages))
        async for chunk in self._llm.stream(request):
            yield chunk

    # ------------------------------------------------------------------
    # Utility / metadata pass-throughs
    # ------------------------------------------------------------------

    async def list_models(self) -> list[dict[str, Any]]:
        """Return available models from the underlying provider."""
        return await self._llm.list_models()

    async def list_model_endpoints(self, model_id: str) -> list[dict[str, Any]]:
        """Return available endpoints for a specific model."""
        return await self._llm.list_model_endpoints(model_id)

    async def get_generation(self, generation_id: str) -> dict[str, Any]:
        """Return generation metadata for a completed request."""
        return await self._llm.get_generation(generation_id)

    async def get_credits(self) -> dict[str, Any]:
        """Return credit/quota info from the underlying provider."""
        return await self._llm.get_credits()