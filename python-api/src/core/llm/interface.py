"""
Provider-agnostic LLM interface — the Dependency Inversion boundary.

All application code depends on this interface, never on a concrete
provider (OpenRouter, OpenAI, etc.).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, AsyncIterator

from src.core.llm.schemas import ChatRequest, ChatResponse, StreamChunk


class LLMInterface(ABC):
    """Abstract base class for all LLM provider adapters."""

    @abstractmethod
    async def chat(self, request: ChatRequest) -> ChatResponse:
        """Non-streaming chat completion."""

    @abstractmethod
    async def stream(self, request: ChatRequest) -> AsyncIterator[StreamChunk]:
        """Streaming chat completion."""

    async def list_models(self) -> list[dict[str, Any]]:
        """Return available models. Override in providers that support it."""
        return []

    async def list_model_endpoints(self, model_id: str) -> list[dict[str, Any]]:
        """Return endpoints for a model. Override in providers that support it."""
        return []

    async def get_generation(self, generation_id: str) -> dict[str, Any]:
        """Return generation metadata. Override in providers that support it."""
        return {}

    async def get_credits(self) -> dict[str, Any]:
        """Return credit/quota information. Override in providers that support it."""
        return {}