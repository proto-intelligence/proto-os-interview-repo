"""
API-layer request and response schemas for the LLM endpoints.

NOTE: No `from __future__ import annotations` — see router.py for explanation.
"""
from typing import Any
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Shared
# ---------------------------------------------------------------------------


class ChatMessageSchema(BaseModel):
    """A single message turn."""
    role: str = Field(..., examples=["user", "assistant", "system"])
    content: str


# ---------------------------------------------------------------------------
# Text completion
# ---------------------------------------------------------------------------


class CompletionRequestSchema(BaseModel):
    """Body for POST /llm/completions."""
    model: str | None = Field(default="google/gemini-3.1-pro-preview", description="Leave empty for server default.")
    prompt: str
    temperature: float | None = Field(default=0.8, ge=0, le=2)
    max_tokens: int | None = Field(default=512, gt=0)
    extra: dict[str, Any] = Field(default_factory=dict)


class CompletionResponseSchema(BaseModel):
    """Response for POST /llm/completions."""
    id: str
    model: str
    text: str
    finish_reason: str | None = None
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


# ---------------------------------------------------------------------------
# Chat completion
# ---------------------------------------------------------------------------


class ChatCompletionRequestSchema(BaseModel):
    """
    Body for POST /llm/chat, /llm/chat/stream, /llm/chat/schema.

    Attributes:
        model:   Model identifier. Leave empty to use the server default.
        schema_: JSON Schema for structured outputs (alias: ``schema``).
    """
    model: str | None = Field(default="google/gemini-3.1-pro-preview", description="Leave empty for server default.")
    messages: list[ChatMessageSchema]
    temperature: float | None = Field(default=1, ge=0, le=2)
    max_tokens: int | None = Field(default=512, gt=0)
    schema_: dict[str, Any] | None = Field(
        default=None,
        alias="schema",
        description="JSON Schema for structured outputs.",
    )
    extra: dict[str, Any] = Field(default_factory=dict)

    model_config = {"populate_by_name": True}


class ChatCompletionResponseSchema(BaseModel):
    """Response for POST /llm/chat and /llm/chat/schema."""
    id: str
    model: str
    content: str
    finish_reason: str | None = None
    prompt_tokens: int = 0
    tokens_completion: int = 0
    total_tokens: int = 0


# ---------------------------------------------------------------------------
# Generation metadata
# ---------------------------------------------------------------------------


class GenerationResponseSchema(BaseModel):
    """Response for GET /llm/generations."""
    id: str | None = None
    model: str | None = None
    total_cost: float | None = None
    tokens_prompt: int | None = None
    tokens_completion: int | None = None
    total_tokens: int | None = None
    created_at: str | None = None


# ---------------------------------------------------------------------------
# WebSocket frames
# ---------------------------------------------------------------------------


class WSIncomingMessage(BaseModel):
    """
    Incoming WebSocket frame.

    Events: ``chat.message``, ``ping``.
    """
    event: str
    message: str | None = "Hello"
    model: str | None = "google/gemini-3.1-pro-preview"
    temperature: float | None = 0.7
    max_tokens: int | None = 512
    stream: bool = False


class WSOutgoingMessage(BaseModel):
    """Outgoing WebSocket frame."""
    event: str
    content: str | None = None
    model: str | None = None
    id: str | None = None
    is_final: bool | None = None
    error: str | None = None