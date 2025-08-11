from unittest.mock import Mock, patch
import pytest


from app.integrations.llm.adapters.openrouter import OpenRouterAdapter
from app.integrations.llm.schemas import (
    ChatCompletionRequest,
    Message,
    ChatCompletionResponse,
)
from app.integrations.llm.schemas import Role


class TestOpenRouterAdapter:
    def _adapter_with_mocks(self) -> OpenRouterAdapter:
        return OpenRouterAdapter(api_key="key")

    def test_init_with_options(self):
        """Test that OpenRouterAdapter can pass timeout and max_retries options"""
        with patch("app.integrations.llm.http.OpenAI") as mock_openai:
            mock_client = Mock()
            mock_openai.return_value = mock_client

            adapter = OpenRouterAdapter(api_key="test_key", timeout=60.0, max_retries=5)

            mock_openai.assert_called_once_with(
                api_key="test_key",
                base_url="https://openrouter.ai/api/v1",
                max_retries=5,
                timeout=60.0,
            )

            assert adapter.http.client == mock_client

    @patch("app.integrations.llm.http.OpenAI")
    def test_chat_completion_success(self, mock_openai):
        mock_client = Mock()
        mock_chat = Mock()
        mock_completions = Mock()

        class MockResponse:
            def __init__(self):
                self.id = "x"
                self.object = "chat.completion"
                self.created = 1
                self.model = "m"
                self.choices = [Mock()]
                self.choices[0].index = 0
                self.choices[0].message.role = "assistant"
                self.choices[0].message.content = "hi"
                self.usage = Mock()
                self.usage.prompt_tokens = 1
                self.usage.completion_tokens = 1

        mock_response = MockResponse()

        mock_client.chat = mock_chat
        mock_chat.completions = mock_completions
        mock_completions.create.return_value = mock_response

        mock_openai.return_value = mock_client

        adapter = self._adapter_with_mocks()
        adapter.http.client = mock_client

        adapter.http.parse_json = Mock(
            return_value={
                "id": "x",
                "object": "chat.completion",
                "created": 1,
                "model": "m",
                "choices": [
                    {"index": 0, "message": {"role": "assistant", "content": "hi"}}
                ],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1},
            }
        )

        req = ChatCompletionRequest(
            model="m", messages=[Message(role=Role.USER, content="hi")]
        )

        out = adapter.chat_completion(req)
        assert isinstance(out, ChatCompletionResponse)
        assert out.choices[0].message.content == "hi"
        mock_completions.create.assert_called_once()

    @patch("app.integrations.llm.http.OpenAI")
    def test_stream_chat_completion(self, mock_openai):
        mock_client = Mock()
        mock_chat = Mock()
        mock_completions = Mock()

        mock_chunk1 = Mock()
        mock_chunk1.id = "x"
        mock_chunk1.choices = [Mock()]
        mock_chunk1.choices[0].index = 0
        mock_chunk1.choices[0].delta.role = "assistant"
        mock_chunk1.choices[0].delta.content = "Hello"
        mock_chunk1.choices[0].finish_reason = None

        mock_chunk2 = Mock()
        mock_chunk2.id = "x"
        mock_chunk2.choices = [Mock()]
        mock_chunk2.choices[0].index = 0
        mock_chunk2.choices[0].delta.role = "assistant"
        mock_chunk2.choices[0].delta.content = " World"
        mock_chunk2.choices[0].finish_reason = None

        mock_stream = [mock_chunk1, mock_chunk2]

        mock_client.chat = mock_chat
        mock_chat.completions = mock_completions
        mock_completions.create.return_value = mock_stream

        mock_openai.return_value = mock_client

        adapter = self._adapter_with_mocks()
        adapter.http.client = mock_client

        req = ChatCompletionRequest(
            model="m", messages=[Message(role=Role.USER, content="hi")], stream=True
        )

        chunks = list(adapter.stream_chat_completion(req))
        assert len(chunks) == 2
        assert isinstance(chunks[0], dict)
        assert chunks[0]["choices"][0]["delta"]["content"] == "Hello"
        assert chunks[1]["choices"][0]["delta"]["content"] == " World"

    @patch("app.integrations.llm.http.OpenAI")
    def test_list_models(self, mock_openai):
        mock_client = Mock()
        mock_client._client = Mock()
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "data": [{"id": "a"}, {"id": "b"}, {"id": None}]
        }
        mock_client._client.get.return_value = mock_response

        mock_openai.return_value = mock_client

        adapter = self._adapter_with_mocks()
        adapter.http.client = mock_client

        models = adapter.list_models()
        assert models == ["a", "b"]

    @patch("app.integrations.llm.http.OpenAI")
    def test_list_model_endpoints_empty_and_nonempty(self, mock_openai):
        mock_client = Mock()
        mock_client._client = Mock()

        mock_response1 = Mock()
        mock_response1.status_code = 200
        mock_response1.json.return_value = {"data": {"endpoints": []}}

        mock_response2 = Mock()
        mock_response2.status_code = 200
        mock_response2.json.return_value = {
            "data": {"endpoints": [{"id": "e1"}, {"id": "e2"}]}
        }

        mock_client._client.get.side_effect = [mock_response1, mock_response2]

        mock_openai.return_value = mock_client

        adapter = self._adapter_with_mocks()
        adapter.http.client = mock_client

        eps_empty = adapter.list_model_endpoints("m")
        eps_nonempty = adapter.list_model_endpoints("m")
        assert eps_empty == []
        assert eps_nonempty == [{"id": "e1"}, {"id": "e2"}]

    @patch("app.integrations.llm.http.OpenAI")
    def test_get_credits_happy(self, mock_openai):
        mock_client = Mock()
        mock_client._client = Mock()
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"quota": 123}
        mock_client._client.get.return_value = mock_response

        mock_openai.return_value = mock_client

        adapter = self._adapter_with_mocks()
        adapter.http.client = mock_client

        credits = adapter.get_credits()
        assert credits == {"quota": 123}

    @patch("app.integrations.llm.http.OpenAI")
    def test_get_generation_success(self, mock_openai):
        mock_client = Mock()
        mock_client._client = Mock()
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "id": "gen-1",
            "created_at": "t",
            "model": "m",
        }
        mock_client._client.get.return_value = mock_response

        mock_openai.return_value = mock_client

        adapter = self._adapter_with_mocks()
        adapter.http.client = mock_client

        gen = adapter.get_generation("gen-1")
        assert gen.id == "gen-1"
        assert gen.created_at == "t"
        assert gen.model == "m"

    @patch("app.integrations.llm.http.OpenAI")
    def test_get_generation_error(self, mock_openai):
        """Test error handling when get_generation fails"""
        mock_client = Mock()
        mock_client._client = Mock()

        mock_response = Mock()
        mock_response.status_code = 404
        mock_response.json.return_value = {"error": {"message": "Generation not found"}}
        mock_client._client.get.return_value = mock_response

        mock_openai.return_value = mock_client

        adapter = self._adapter_with_mocks()
        adapter.http.client = mock_client

        from app.integrations.llm.errors import LLMError

        with pytest.raises(LLMError) as exc_info:
            adapter.get_generation("gen-1")

        assert "Generation not found" in str(exc_info.value)
