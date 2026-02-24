"""
Domain-level schemas for LLM interactions.

These live at the core layer and are completely provider-agnostic.
Provider adapters map to/from these types; the API layer also uses them
so that swapping a provider never touches routers or consumers.
"""
from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    """A single message in a conversation."""

    role: Literal["system", "user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    """
    Provider-agnostic chat completion request.

    Attributes:
        model:           Model identifier string (e.g. ``"openai/gpt-4o"``).
        messages:        Ordered list of conversation turns.
        temperature:     Sampling temperature (0-2).
        max_tokens:      Maximum tokens to generate.
        stream:          Whether to stream the response.
        response_schema: Optional JSON Schema dict for structured outputs.
        extra:           Passthrough dict for provider-specific params.
    """

    model: str
    messages: list[ChatMessage]
    temperature: float | None = Field(default=1, ge=0, le=2)
    max_tokens: int | None = Field(default=512, gt=0)
    stream: bool = False
    response_schema: dict[str, Any] | None = None
    extra: dict[str, Any] = Field(default_factory=dict)


class ChatResponse(BaseModel):
    """
    Provider-agnostic chat completion response.

    Attributes:
        id:               Provider-assigned generation ID.
        model:            Model that produced the response.
        content:          Full text of the assistant reply.
        finish_reason:    Why generation stopped (``"stop"``, ``"length"`` …).
        prompt_tokens:    Tokens consumed by the prompt.
        completion_tokens: Tokens in the completion.
        total_tokens:     Total tokens used.
        raw:              The raw provider response dict (for debugging).
    """

    id: str
    model: str
    content: str
    finish_reason: str | None = None
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    raw: dict[str, Any] = Field(default_factory=dict)


class StreamChunk(BaseModel):
    """A single streamed content delta."""

    id: str
    model: str
    delta: str          # incremental text content
    finish_reason: str | None = None
    is_final: bool = False