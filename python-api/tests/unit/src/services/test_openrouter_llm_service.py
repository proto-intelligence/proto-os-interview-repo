"""
Unit tests for OpenRouterClient.

All HTTP calls are intercepted with respx so no real network requests
are made. Tests focus on behavior: correct request construction, response
parsing, and typed exception mapping.
"""
import json
import pytest
import respx
import httpx

from integrations.openrouter.client import OpenRouterClient
from integrations.openrouter.exceptions import (
    OpenRouterAPIError,
    OpenRouterAuthError,
    OpenRouterRateLimitError,
    OpenRouterTimeoutError,
)
from integrations.openrouter.models import (
    ChatCompletionRequest,
    CompletionRequest,
    MessageParam,
)


# ---------------------------------------------------------------------------
# Initialization
# ---------------------------------------------------------------------------

class TestOpenRouterClientInitialization:
    """Test suite for OpenRouterClient initialization."""

    def test_initializes_with_explicit_api_key(self, api_key):
        """Should store the provided API key."""
        client = OpenRouterClient(api_key=api_key)
        assert client._api_key == api_key

    def test_initializes_with_env_variable(self, monkeypatch, api_key):
        """Should read API key from environment when not passed explicitly."""
        monkeypatch.setenv("OPENROUTER_API_KEY", api_key)
        client = OpenRouterClient()
        assert client._api_key == api_key

    def test_raises_auth_error_when_no_key(self, monkeypatch):
        """Should raise OpenRouterAuthError when no key is available."""
        monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
        with pytest.raises(OpenRouterAuthError):
            OpenRouterClient(api_key="")

    def test_strips_trailing_slash_from_base_url(self, api_key):
        """Should normalise base URL by stripping trailing slashes."""
        client = OpenRouterClient(api_key=api_key, base_url="https://example.com/api/")
        assert not client._base_url.endswith("/")

    def test_stores_custom_timeout(self, api_key):
        """Should store a custom timeout value."""
        client = OpenRouterClient(api_key=api_key, timeout=30.0)
        assert client._timeout == 30.0

    def test_headers_contain_authorization(self, openrouter_client, api_key):
        """Authorization header should use Bearer scheme."""
        headers = openrouter_client._headers()
        assert headers["Authorization"] == f"Bearer {api_key}"

    def test_headers_contain_content_type(self, openrouter_client):
        """Content-Type header should be application/json."""
        headers = openrouter_client._headers()
        assert headers["Content-Type"] == "application/json"


# ---------------------------------------------------------------------------
# _raise_for_status
# ---------------------------------------------------------------------------

class TestRaiseForStatus:
    """Test suite for HTTP status → exception mapping."""

    def _mock_response(self, status_code: int, body: dict | None = None):
        content = json.dumps(body or {}).encode()
        return httpx.Response(status_code, content=content)

    def test_200_does_not_raise(self, openrouter_client):
        resp = self._mock_response(200)
        openrouter_client._raise_for_status(resp)  # should not raise

    def test_401_raises_auth_error(self, openrouter_client):
        with pytest.raises(OpenRouterAuthError) as exc_info:
            openrouter_client._raise_for_status(self._mock_response(401))
        assert exc_info.value.status_code == 401

    def test_429_raises_rate_limit_error(self, openrouter_client):
        with pytest.raises(OpenRouterRateLimitError) as exc_info:
            openrouter_client._raise_for_status(self._mock_response(429))
        assert exc_info.value.status_code == 429

    def test_400_raises_api_error(self, openrouter_client):
        body = {"error": {"message": "Bad request"}}
        with pytest.raises(OpenRouterAPIError) as exc_info:
            openrouter_client._raise_for_status(self._mock_response(400, body))
        assert exc_info.value.status_code == 400
        assert "Bad request" in str(exc_info.value)

    def test_500_raises_api_error(self, openrouter_client):
        with pytest.raises(OpenRouterAPIError) as exc_info:
            openrouter_client._raise_for_status(self._mock_response(500))
        assert exc_info.value.status_code == 500

    def test_error_message_falls_back_to_text(self, openrouter_client):
        """Should use raw text when error body is not parseable JSON."""
        resp = httpx.Response(400, content=b"plain error text")
        with pytest.raises(OpenRouterAPIError) as exc_info:
            openrouter_client._raise_for_status(resp)
        assert "plain error text" in str(exc_info.value)


# ---------------------------------------------------------------------------
# chat_completion
# ---------------------------------------------------------------------------

class TestChatCompletion:
    """Test suite for chat_completion method."""

    def _request(self):
        return ChatCompletionRequest(
            model="openai/gpt-4o",
            messages=[MessageParam(role="user", content="Hello")],
        )

    def _response_body(self):
        return {
            "id": "gen-abc",
            "model": "openai/gpt-4o",
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": "Hi!"},
                    "finish_reason": "stop",
                }
            ],
            "usage": {"prompt_tokens": 5, "completion_tokens": 3, "total_tokens": 8},
        }

    @pytest.mark.asyncio
    @respx.mock
    async def test_returns_chat_completion_response(self, openrouter_client):
        """Should parse a 200 response into ChatCompletionResponse."""
        respx.post("https://openrouter.ai/api/v1/chat/completions").mock(
            return_value=httpx.Response(200, json=self._response_body())
        )
        result = await openrouter_client.chat_completion(self._request())
        assert result.id == "gen-abc"
        assert result.choices[0].message.content == "Hi!"

    @pytest.mark.asyncio
    @respx.mock
    async def test_enforces_stream_false(self, openrouter_client):
        """Should always set stream=False in the payload."""
        route = respx.post("https://openrouter.ai/api/v1/chat/completions").mock(
            return_value=httpx.Response(200, json=self._response_body())
        )
        req = self._request()
        req.stream = True  # caller tries to enable streaming
        await openrouter_client.chat_completion(req)
        sent_body = json.loads(route.calls[0].request.content)
        assert sent_body["stream"] is False

    @pytest.mark.asyncio
    @respx.mock
    async def test_raises_auth_error_on_401(self, openrouter_client):
        respx.post("https://openrouter.ai/api/v1/chat/completions").mock(
            return_value=httpx.Response(401)
        )
        with pytest.raises(OpenRouterAuthError):
            await openrouter_client.chat_completion(self._request())

    @pytest.mark.asyncio
    @respx.mock
    async def test_raises_rate_limit_error_on_429(self, openrouter_client):
        respx.post("https://openrouter.ai/api/v1/chat/completions").mock(
            return_value=httpx.Response(429)
        )
        with pytest.raises(OpenRouterRateLimitError):
            await openrouter_client.chat_completion(self._request())

    @pytest.mark.asyncio
    @respx.mock
    async def test_raises_api_error_on_500(self, openrouter_client):
        respx.post("https://openrouter.ai/api/v1/chat/completions").mock(
            return_value=httpx.Response(500, json={"error": {"message": "Server error"}})
        )
        with pytest.raises(OpenRouterAPIError):
            await openrouter_client.chat_completion(self._request())

    @pytest.mark.asyncio
    async def test_raises_timeout_error_on_timeout(self, openrouter_client, mocker):
        """Should wrap httpx.TimeoutException as OpenRouterTimeoutError."""
        mocker.patch.object(
            openrouter_client, "_build_client",
            side_effect=httpx.TimeoutException("timed out")
        )
        with pytest.raises(OpenRouterTimeoutError):
            await openrouter_client.chat_completion(self._request())

    @pytest.mark.asyncio
    @respx.mock
    async def test_includes_authorization_header(self, openrouter_client, api_key):
        """Should send the correct Authorization header."""
        route = respx.post("https://openrouter.ai/api/v1/chat/completions").mock(
            return_value=httpx.Response(200, json=self._response_body())
        )
        await openrouter_client.chat_completion(self._request())
        assert route.calls[0].request.headers["authorization"] == f"Bearer {api_key}"


# ---------------------------------------------------------------------------
# completion
# ---------------------------------------------------------------------------

class TestCompletion:
    """Test suite for text completion method."""

    def _request(self):
        return CompletionRequest(model="openai/gpt-4o", prompt="Say hello")

    def _response_body(self):
        return {
            "id": "cmpl-1",
            "model": "openai/gpt-4o",
            "choices": [{"text": "Hello!", "index": 0, "finish_reason": "stop"}],
        }

    @pytest.mark.asyncio
    @respx.mock
    async def test_returns_completion_response(self, openrouter_client):
        respx.post("https://openrouter.ai/api/v1/completions").mock(
            return_value=httpx.Response(200, json=self._response_body())
        )
        result = await openrouter_client.completion(self._request())
        assert result.id == "cmpl-1"
        assert result.choices[0].text == "Hello!"

    @pytest.mark.asyncio
    @respx.mock
    async def test_raises_auth_error_on_401(self, openrouter_client):
        respx.post("https://openrouter.ai/api/v1/completions").mock(
            return_value=httpx.Response(401)
        )
        with pytest.raises(OpenRouterAuthError):
            await openrouter_client.completion(self._request())

    @pytest.mark.asyncio
    @respx.mock
    async def test_raises_api_error_on_400(self, openrouter_client):
        respx.post("https://openrouter.ai/api/v1/completions").mock(
            return_value=httpx.Response(400, json={"error": {"message": "bad"}})
        )
        with pytest.raises(OpenRouterAPIError):
            await openrouter_client.completion(self._request())


# ---------------------------------------------------------------------------
# get_generation
# ---------------------------------------------------------------------------

class TestGetGeneration:
    """Test suite for get_generation method."""

    def _response_body(self):
        return {
            "id": "gen-abc",
            "model": "openai/gpt-4o",
            "total_cost": 0.001,
            "created_at": "2024-01-01T00:00:00Z",
        }

    @pytest.mark.asyncio
    @respx.mock
    async def test_returns_generation_response(self, openrouter_client):
        respx.get("https://openrouter.ai/api/v1/generation").mock(
            return_value=httpx.Response(200, json=self._response_body())
        )
        result = await openrouter_client.get_generation("gen-abc")
        assert result.id == "gen-abc"
        assert result.total_cost == 0.001

    @pytest.mark.asyncio
    @respx.mock
    async def test_passes_id_as_query_param(self, openrouter_client):
        route = respx.get("https://openrouter.ai/api/v1/generation").mock(
            return_value=httpx.Response(200, json=self._response_body())
        )
        await openrouter_client.get_generation("gen-abc")
        assert "id=gen-abc" in str(route.calls[0].request.url)

    @pytest.mark.asyncio
    @respx.mock
    async def test_raises_api_error_on_404(self, openrouter_client):
        respx.get("https://openrouter.ai/api/v1/generation").mock(
            return_value=httpx.Response(404, json={"error": {"message": "not found"}})
        )
        with pytest.raises(OpenRouterAPIError):
            await openrouter_client.get_generation("bad-id")


# ---------------------------------------------------------------------------
# list_models
# ---------------------------------------------------------------------------

class TestListModels:
    """Test suite for list_models method."""

    def _response_body(self):
        return {
            "data": [
                {"id": "openai/gpt-4o", "name": "GPT-4o"},
                {"id": "anthropic/claude-3", "name": "Claude 3"},
            ]
        }

    @pytest.mark.asyncio
    @respx.mock
    async def test_returns_models_response(self, openrouter_client):
        respx.get("https://openrouter.ai/api/v1/models").mock(
            return_value=httpx.Response(200, json=self._response_body())
        )
        result = await openrouter_client.list_models()
        assert len(result.data) == 2
        assert result.data[0].id == "openai/gpt-4o"

    @pytest.mark.asyncio
    @respx.mock
    async def test_returns_empty_list_when_no_models(self, openrouter_client):
        respx.get("https://openrouter.ai/api/v1/models").mock(
            return_value=httpx.Response(200, json={"data": []})
        )
        result = await openrouter_client.list_models()
        assert result.data == []

    @pytest.mark.asyncio
    @respx.mock
    async def test_raises_api_error_on_500(self, openrouter_client):
        respx.get("https://openrouter.ai/api/v1/models").mock(
            return_value=httpx.Response(500)
        )
        with pytest.raises(OpenRouterAPIError):
            await openrouter_client.list_models()


# ---------------------------------------------------------------------------
# list_model_endpoints
# ---------------------------------------------------------------------------

class TestListModelEndpoints:
    """Test suite for list_model_endpoints method."""

    def _response_body(self):
        return {
            "data": {
                "endpoints": [
                    {"name": "OpenAI", "model_id": "openai/gpt-4o", "model_name": "GPT-4o", "context_length": 128000, "max_completion_tokens": 4096},
                    {"name": "Azure", "model_id": "openai/gpt-4o-azure", "model_name": "GPT-4o Azure", "context_length": 128000, "max_completion_tokens": 4096},
                ]
            }
        }

    @pytest.mark.asyncio
    @respx.mock
    async def test_returns_endpoints_response(self, openrouter_client):
        respx.get("https://openrouter.ai/api/v1/models/openai/gpt-4o/endpoints").mock(
            return_value=httpx.Response(200, json=self._response_body())
        )
        result = await openrouter_client.list_model_endpoints("openai/gpt-4o")
        assert len(result.data.endpoints) == 2
        assert result.data.endpoints[0].name == "OpenAI"

    @pytest.mark.asyncio
    @respx.mock
    async def test_uses_correct_url_for_model_id(self, openrouter_client):
        route = respx.get("https://openrouter.ai/api/v1/models/openai/gpt-4o/endpoints").mock(
            return_value=httpx.Response(200, json=self._response_body())
        )
        await openrouter_client.list_model_endpoints("openai/gpt-4o")
        assert route.called

    @pytest.mark.asyncio
    @respx.mock
    async def test_raises_auth_error_on_401(self, openrouter_client):
        respx.get("https://openrouter.ai/api/v1/models/openai/gpt-4o/endpoints").mock(
            return_value=httpx.Response(401)
        )
        with pytest.raises(OpenRouterAuthError):
            await openrouter_client.list_model_endpoints("openai/gpt-4o")


# ---------------------------------------------------------------------------
# get_credits
# ---------------------------------------------------------------------------

class TestGetCredits:
    """Test suite for get_credits method."""

    def _response_body(self):
        return {
            "total_credits": 100.0,
            "total_usage": 5.5,
            "remaining_credits": 94.5,
        }

    @pytest.mark.asyncio
    @respx.mock
    async def test_returns_credits_response(self, openrouter_client):
        respx.get("https://openrouter.ai/api/v1/credits").mock(
            return_value=httpx.Response(200, json=self._response_body())
        )
        result = await openrouter_client.get_credits()
        assert result.remaining_credits == 94.5
        assert result.total_credits == 100.0

    @pytest.mark.asyncio
    @respx.mock
    async def test_raises_auth_error_on_401(self, openrouter_client):
        respx.get("https://openrouter.ai/api/v1/credits").mock(
            return_value=httpx.Response(401)
        )
        with pytest.raises(OpenRouterAuthError):
            await openrouter_client.get_credits()

    @pytest.mark.asyncio
    async def test_raises_timeout_error_on_timeout(self, openrouter_client, mocker):
        mocker.patch.object(
            openrouter_client, "_build_client",
            side_effect=httpx.TimeoutException("timed out")
        )
        with pytest.raises(OpenRouterTimeoutError):
            await openrouter_client.get_credits()