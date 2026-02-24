"""
Unit tests for ChatCompletionConsumer.

The LLMInterface is mocked so tests are isolated from any provider.
Tests verify that the consumer correctly translates inputs, delegates
to the interface, and passes results through unchanged.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, call

from src.core.llm.schemas import ChatResponse, StreamChunk
from src.core.llm.consumer import ChatCompletionConsumer


def _make_stream_chunk(delta, is_final=False):
    return StreamChunk(
        id="chunk-1",
        model="openai/gpt-4o",
        delta=delta,
        is_final=is_final,
    )


def _make_async_gen(chunks):
    """Return a callable that, when called, yields the given chunks."""
    async def _gen(*args, **kwargs):
        for c in chunks:
            yield c
    return _gen


# ---------------------------------------------------------------------------
# Initialization
# ---------------------------------------------------------------------------

class TestChatCompletionConsumerInitialization:
    """Test suite for consumer initialization."""

    def test_stores_injected_llm(self, mock_llm_interface):
        consumer = ChatCompletionConsumer(llm=mock_llm_interface)
        assert consumer._llm is mock_llm_interface


# ---------------------------------------------------------------------------
# complete
# ---------------------------------------------------------------------------

class TestChatCompletionConsumerComplete:
    """Test suite for the complete method."""

    @pytest.mark.asyncio
    async def test_returns_chat_response(self, consumer, mock_llm_interface, sample_messages, sample_chat_response):
        """Should return the ChatResponse from the interface."""
        mock_llm_interface.chat.return_value = sample_chat_response
        result = await consumer.complete(messages=sample_messages, model="openai/gpt-4o")
        assert result.content == "Hello there!"
        assert result.id == "gen-abc123"

    @pytest.mark.asyncio
    async def test_passes_model_to_interface(self, consumer, mock_llm_interface, sample_messages, sample_chat_response):
        """Should pass the model string to the LLMInterface."""
        mock_llm_interface.chat.return_value = sample_chat_response
        await consumer.complete(messages=sample_messages, model="anthropic/claude-3")
        call_request = mock_llm_interface.chat.call_args[0][0]
        assert call_request.model == "anthropic/claude-3"

    @pytest.mark.asyncio
    async def test_passes_messages_to_interface(self, consumer, mock_llm_interface, sample_messages, sample_chat_response):
        """Should correctly convert dicts to ChatMessage objects."""
        mock_llm_interface.chat.return_value = sample_chat_response
        await consumer.complete(messages=sample_messages, model="openai/gpt-4o")
        call_request = mock_llm_interface.chat.call_args[0][0]
        assert len(call_request.messages) == 2
        assert call_request.messages[0].role == "system"
        assert call_request.messages[1].role == "user"

    @pytest.mark.asyncio
    async def test_passes_temperature_to_interface(self, consumer, mock_llm_interface, sample_messages, sample_chat_response):
        mock_llm_interface.chat.return_value = sample_chat_response
        await consumer.complete(messages=sample_messages, model="openai/gpt-4o", temperature=0.5)
        call_request = mock_llm_interface.chat.call_args[0][0]
        assert call_request.temperature == 0.5

    @pytest.mark.asyncio
    async def test_passes_max_tokens_to_interface(self, consumer, mock_llm_interface, sample_messages, sample_chat_response):
        mock_llm_interface.chat.return_value = sample_chat_response
        await consumer.complete(messages=sample_messages, model="openai/gpt-4o", max_tokens=100)
        call_request = mock_llm_interface.chat.call_args[0][0]
        assert call_request.max_tokens == 100

    @pytest.mark.asyncio
    async def test_passes_response_schema(self, consumer, mock_llm_interface, sample_messages, sample_chat_response):
        schema = {"type": "object", "properties": {"answer": {"type": "string"}}}
        mock_llm_interface.chat.return_value = sample_chat_response
        await consumer.complete(messages=sample_messages, model="openai/gpt-4o", response_schema=schema)
        call_request = mock_llm_interface.chat.call_args[0][0]
        assert call_request.response_schema == schema

    @pytest.mark.asyncio
    async def test_stream_is_always_false(self, consumer, mock_llm_interface, sample_messages, sample_chat_response):
        """complete() should always set stream=False on the request."""
        mock_llm_interface.chat.return_value = sample_chat_response
        await consumer.complete(messages=sample_messages, model="openai/gpt-4o")
        call_request = mock_llm_interface.chat.call_args[0][0]
        assert call_request.stream is False

    @pytest.mark.asyncio
    async def test_extra_defaults_to_empty_dict(self, consumer, mock_llm_interface, sample_messages, sample_chat_response):
        mock_llm_interface.chat.return_value = sample_chat_response
        await consumer.complete(messages=sample_messages, model="openai/gpt-4o")
        call_request = mock_llm_interface.chat.call_args[0][0]
        assert call_request.extra == {}

    @pytest.mark.asyncio
    async def test_passes_extra_to_interface(self, consumer, mock_llm_interface, sample_messages, sample_chat_response):
        mock_llm_interface.chat.return_value = sample_chat_response
        await consumer.complete(messages=sample_messages, model="openai/gpt-4o", extra={"top_k": 50})
        call_request = mock_llm_interface.chat.call_args[0][0]
        assert call_request.extra == {"top_k": 50}

    @pytest.mark.asyncio
    async def test_propagates_exception_from_interface(self, consumer, mock_llm_interface, sample_messages):
        mock_llm_interface.chat.side_effect = RuntimeError("llm failed")
        with pytest.raises(RuntimeError, match="llm failed"):
            await consumer.complete(messages=sample_messages, model="openai/gpt-4o")


# ---------------------------------------------------------------------------
# stream
# ---------------------------------------------------------------------------

class TestChatCompletionConsumerStream:
    """Test suite for the stream method.

    Because LLMInterface.stream is an async generator (not a coroutine),
    we replace mock_llm_interface.stream with a plain async-generator
    function.  A MagicMock wrapper records the call so we can still
    inspect call_args.
    """

    async def _collect(self, consumer, messages, model="openai/gpt-4o", **kwargs):
        chunks = []
        async for chunk in consumer.stream(messages=messages, model=model, **kwargs):
            chunks.append(chunk)
        return chunks

    def _mock_stream_with_spy(self, mock_llm, chunks):
        """
        Replace mock_llm.stream with an async-generator function that also
        records the arguments it was called with on a MagicMock spy.
        The spy is returned so tests can inspect .call_args.
        """
        spy = MagicMock()

        async def _gen(*args, **kwargs):
            spy(*args, **kwargs)
            for c in chunks:
                yield c

        mock_llm.stream = _gen
        return spy

    @pytest.mark.asyncio
    async def test_yields_chunks_from_interface(self, consumer, mock_llm_interface, sample_messages):
        """Should yield StreamChunk objects for each SSE event."""
        raw = [_make_stream_chunk("Hi"), _make_stream_chunk("!", is_final=True)]
        self._mock_stream_with_spy(mock_llm_interface, raw)
        chunks = await self._collect(consumer, sample_messages)
        assert len(chunks) == 2
        assert chunks[0].delta == "Hi"
        assert chunks[1].delta == "!"

    @pytest.mark.asyncio
    async def test_stream_is_true_on_request(self, consumer, mock_llm_interface, sample_messages):
        """stream() should always set stream=True on the ChatRequest."""
        spy = self._mock_stream_with_spy(mock_llm_interface, [])
        await self._collect(consumer, sample_messages)
        captured_request = spy.call_args[0][0]
        assert captured_request.stream is True

    @pytest.mark.asyncio
    async def test_passes_temperature_to_interface(self, consumer, mock_llm_interface, sample_messages):
        spy = self._mock_stream_with_spy(mock_llm_interface, [])
        await self._collect(consumer, sample_messages, temperature=0.7)
        assert spy.call_args[0][0].temperature == 0.7

    @pytest.mark.asyncio
    async def test_passes_max_tokens_to_interface(self, consumer, mock_llm_interface, sample_messages):
        spy = self._mock_stream_with_spy(mock_llm_interface, [])
        await self._collect(consumer, sample_messages, max_tokens=256)
        assert spy.call_args[0][0].max_tokens == 256

    @pytest.mark.asyncio
    async def test_passes_model_to_interface(self, consumer, mock_llm_interface, sample_messages):
        spy = self._mock_stream_with_spy(mock_llm_interface, [])
        await self._collect(consumer, sample_messages, model="anthropic/claude-3")
        assert spy.call_args[0][0].model == "anthropic/claude-3"

    @pytest.mark.asyncio
    async def test_handles_empty_stream(self, consumer, mock_llm_interface, sample_messages):
        """Should yield nothing when the stream is empty."""
        self._mock_stream_with_spy(mock_llm_interface, [])
        chunks = await self._collect(consumer, sample_messages)
        assert chunks == []

    @pytest.mark.asyncio
    async def test_propagates_exception_from_interface(self, consumer, mock_llm_interface, sample_messages):
        """Should propagate exceptions raised inside the generator."""
        async def _raise(*args, **kwargs):
            raise RuntimeError("stream error")
            yield  # make it an async generator
        mock_llm_interface.stream = _raise
        with pytest.raises(RuntimeError, match="stream error"):
            await self._collect(consumer, sample_messages)


# ---------------------------------------------------------------------------
# list_models
# ---------------------------------------------------------------------------

class TestChatCompletionConsumerListModels:
    """Test suite for list_models pass-through."""

    @pytest.mark.asyncio
    async def test_returns_models_from_interface(self, consumer, mock_llm_interface):
        mock_llm_interface.list_models.return_value = [{"id": "openai/gpt-4o"}]
        result = await consumer.list_models()
        assert result == [{"id": "openai/gpt-4o"}]

    @pytest.mark.asyncio
    async def test_delegates_to_interface(self, consumer, mock_llm_interface):
        mock_llm_interface.list_models.return_value = []
        await consumer.list_models()
        mock_llm_interface.list_models.assert_called_once()


# ---------------------------------------------------------------------------
# list_model_endpoints
# ---------------------------------------------------------------------------

class TestChatCompletionConsumerListModelEndpoints:
    """Test suite for list_model_endpoints pass-through."""

    @pytest.mark.asyncio
    async def test_returns_endpoints_from_interface(self, consumer, mock_llm_interface):
        mock_llm_interface.list_model_endpoints.return_value = [{"name": "OpenAI"}]
        result = await consumer.list_model_endpoints("openai/gpt-4o")
        assert result == [{"name": "OpenAI"}]

    @pytest.mark.asyncio
    async def test_passes_model_id(self, consumer, mock_llm_interface):
        mock_llm_interface.list_model_endpoints.return_value = []
        await consumer.list_model_endpoints("openai/gpt-4o")
        mock_llm_interface.list_model_endpoints.assert_called_once_with("openai/gpt-4o")


# ---------------------------------------------------------------------------
# get_generation
# ---------------------------------------------------------------------------

class TestChatCompletionConsumerGetGeneration:
    """Test suite for get_generation pass-through."""

    @pytest.mark.asyncio
    async def test_returns_generation_from_interface(self, consumer, mock_llm_interface):
        mock_llm_interface.get_generation.return_value = {"id": "gen-1", "total_cost": 0.001}
        result = await consumer.get_generation("gen-1")
        assert result["id"] == "gen-1"

    @pytest.mark.asyncio
    async def test_passes_generation_id(self, consumer, mock_llm_interface):
        mock_llm_interface.get_generation.return_value = {}
        await consumer.get_generation("gen-abc")
        mock_llm_interface.get_generation.assert_called_once_with("gen-abc")


# ---------------------------------------------------------------------------
# get_credits
# ---------------------------------------------------------------------------

class TestChatCompletionConsumerGetCredits:
    """Test suite for get_credits pass-through."""

    @pytest.mark.asyncio
    async def test_returns_credits_from_interface(self, consumer, mock_llm_interface):
        mock_llm_interface.get_credits.return_value = {"remaining_credits": 90.0}
        result = await consumer.get_credits()
        assert result["remaining_credits"] == 90.0

    @pytest.mark.asyncio
    async def test_delegates_to_interface(self, consumer, mock_llm_interface):
        mock_llm_interface.get_credits.return_value = {}
        await consumer.get_credits()
        mock_llm_interface.get_credits.assert_called_once()