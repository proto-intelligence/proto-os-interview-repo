"""
Shared pytest fixtures used across all test modules.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock

from integrations.openrouter.client import OpenRouterClient
from integrations.openrouter.models import (
    ChatCompletionChoice,
    ChatCompletionChunk,
    ChatCompletionResponse,
    CompletionChoice,
    CompletionResponse,
    CreditsResponse,
    DeltaContent,
    GenerationResponse,
    MessageParam,
    ModelEndpoint,
    ModelEndpointsResponse,
    ModelInfo,
    ModelsResponse,
    StreamChoice,
    UsageStats,
)
from src.core.llm.schemas import ChatResponse, StreamChunk
from src.infrastructure.services.llm import OpenRouterLLMService
from src.core.llm.consumer import ChatCompletionConsumer


# ---------------------------------------------------------------------------
# API key / client fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def api_key():
    return "test-api-key-12345"


@pytest.fixture
def openrouter_client(api_key):
    return OpenRouterClient(api_key=api_key)


# ---------------------------------------------------------------------------
# Canned OpenRouter model responses
# ---------------------------------------------------------------------------

@pytest.fixture
def usage():
    return UsageStats(prompt_tokens=10, completion_tokens=20, total_tokens=30)


@pytest.fixture
def chat_response_payload(usage):
    return ChatCompletionResponse(
        id="gen-abc123",
        model="openai/gpt-4o",
        choices=[
            ChatCompletionChoice(
                index=0,
                message=MessageParam(role="assistant", content="Hello there!"),
                finish_reason="stop",
            )
        ],
        usage=usage,
        created=1700000000,
    )


@pytest.fixture
def completion_response_payload(usage):
    return CompletionResponse(
        id="cmpl-xyz",
        model="openai/gpt-4o",
        choices=[CompletionChoice(text="Completed text", index=0, finish_reason="stop")],
        usage=usage,
    )


@pytest.fixture
def generation_response_payload():
    return GenerationResponse(
        id="gen-abc123",
        model="openai/gpt-4o",
        total_cost=0.0012,
        created_at="2024-01-01T00:00:00Z",
    )


@pytest.fixture
def models_response_payload():
    return ModelsResponse(
        data=[
            ModelInfo(id="openai/gpt-4o", name="GPT-4o"),
            ModelInfo(id="anthropic/claude-3", name="Claude 3"),
        ]
    )


@pytest.fixture
def model_endpoints_response_payload():
    return ModelEndpointsResponse(
        data=[
            ModelEndpoint(context_length=128000),
            ModelEndpoint(context_length=128000),
        ]
    )


@pytest.fixture
def credits_response_payload():
    return CreditsResponse(
        total_credits=100.0,
        total_usage=5.5,
        remaining_credits=94.5,
    )


@pytest.fixture
def stream_chunks():
    """Two content chunks (no synthetic final sentinel — that is added by the service layer)."""
    def _make_chunk(content, finish_reason=None):
        return ChatCompletionChunk(
            id="chunk-1",
            model="openai/gpt-4o",
            choices=[
                StreamChoice(
                    index=0,
                    delta=DeltaContent(content=content),
                    finish_reason=finish_reason,
                )
            ],
        )
    return [
        _make_chunk("Hello"),
        _make_chunk(" world", finish_reason="stop"),
    ]


# ---------------------------------------------------------------------------
# Service / consumer fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_openrouter_client():
    return AsyncMock(spec=OpenRouterClient)


@pytest.fixture
def llm_service(mock_openrouter_client):
    return OpenRouterLLMService(client=mock_openrouter_client)


@pytest.fixture
def mock_llm_interface():
    from src.core.llm.interface import LLMInterface
    return AsyncMock(spec=LLMInterface)


@pytest.fixture
def consumer(mock_llm_interface):
    return ChatCompletionConsumer(llm=mock_llm_interface)


@pytest.fixture
def sample_messages():
    return [
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "Hello!"},
    ]


@pytest.fixture
def sample_chat_response():
    return ChatResponse(
        id="gen-abc123",
        model="openai/gpt-4o",
        content="Hello there!",
        finish_reason="stop",
        prompt_tokens=10,
        completion_tokens=20,
        total_tokens=30,
    )