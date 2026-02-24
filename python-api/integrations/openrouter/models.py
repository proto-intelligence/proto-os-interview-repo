"""
Pydantic models for OpenRouter API request and response objects.

Mirrors the OpenRouter API contract:
https://openrouter.ai/docs

These models are intentionally kept at the integration boundary — they
represent the wire format, not the application domain.
"""
from __future__ import annotations

from typing import Any, Literal, Optional, List, Dict
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Shared primitives
# ---------------------------------------------------------------------------


class MessageParam(BaseModel):
    """A single message in a chat history."""

    role: Literal["system", "user", "assistant", "tool"]
    content: str


class UsageStats(BaseModel):
    """Token usage returned by the API."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


# ---------------------------------------------------------------------------
# Chat Completion
# ---------------------------------------------------------------------------


class ChatCompletionRequest(BaseModel):
    """
    Request body for POST /chat/completions.

    Only the most commonly used fields are modelled here.
    Pass extra provider-specific params via `extra_body`.
    """

    model: str
    messages: list[MessageParam]
    stream: bool = False
    temperature: float | None = Field(default=None, ge=0, le=2)
    max_tokens: int | None = Field(default=None, gt=0)
    top_p: float | None = Field(default=None, ge=0, le=1)
    # Structured output schema (JSON Schema object)
    response_format: dict[str, Any] | None = None
    # Forwarded verbatim to the upstream provider
    extra_body: dict[str, Any] | None = None


class ChatCompletionChoice(BaseModel):
    index: int
    message: MessageParam
    finish_reason: str | None = None


class ChatCompletionResponse(BaseModel):
    """Response from POST /chat/completions (non-streaming)."""

    id: str
    model: str
    choices: list[ChatCompletionChoice]
    usage: UsageStats | None = None
    created: int | None = None


# ---------------------------------------------------------------------------
# Streaming delta
# ---------------------------------------------------------------------------


class DeltaContent(BaseModel):
    role: str | None = None
    content: str | None = None


class StreamChoice(BaseModel):
    index: int
    delta: DeltaContent
    finish_reason: str | None = None


class ChatCompletionChunk(BaseModel):
    """A single SSE chunk returned during streaming."""

    id: str
    model: str
    choices: list[StreamChoice]


# ---------------------------------------------------------------------------
# Text Completion (legacy)
# ---------------------------------------------------------------------------


class CompletionRequest(BaseModel):
    """Request body for POST /completions."""

    model: str
    prompt: str
    max_tokens: int | None = Field(default=None, gt=0)
    temperature: float | None = Field(default=None, ge=0, le=2)
    stream: bool = False


class CompletionChoice(BaseModel):
    text: str
    index: int
    finish_reason: str | None = None


class CompletionResponse(BaseModel):
    """Response from POST /completions."""

    id: str
    model: str
    choices: list[CompletionChoice]
    usage: UsageStats | None = None


# ---------------------------------------------------------------------------
# Generation details
# ---------------------------------------------------------------------------


class GenerationResponse(BaseModel):
    """Response from GET /generation?id=<id>."""

    id: str
    model: str | None = None
    total_cost: float | None = None
    latency: int | None = None
    tokens_prompt: int | None = None
    tokens_completion: int | None = None
    # usage: UsageStats | None = None
    created_at: str | None = None


# ---------------------------------------------------------------------------
# Models list
# ---------------------------------------------------------------------------


class ModelInfo(BaseModel):
    id: str
    name: str | None = None
    description: str | None = None
    context_length: int | None = None
    pricing: dict[str, Any] | None = None


class ModelsResponse(BaseModel):
    data: list[ModelInfo]


# ---------------------------------------------------------------------------
# Model endpoints
# ---------------------------------------------------------------------------


class ModelEndpoint(BaseModel):
    name: Optional[str]
    model_id: Optional[str]
    model_name: Optional[str]
    context_length: Optional[int]
    max_completion_tokens: Optional[int]
    pricing: Optional[Dict[str, Any]] = None


class ModelData(BaseModel):
    endpoints: Optional[List[ModelEndpoint]] = None


class ModelEndpointsResponse(BaseModel):
    data: Optional[ModelData]


# ---------------------------------------------------------------------------
# Credits
# ---------------------------------------------------------------------------


class CreditsResponse(BaseModel):
    """Response from GET /credits."""

    total_credits: float | None = None
    total_usage: float | None = None
    remaining_credits: float | None = None
