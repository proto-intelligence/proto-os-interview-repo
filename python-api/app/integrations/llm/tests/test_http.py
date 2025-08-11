from unittest.mock import Mock, patch

import pytest

from app.integrations.llm.http import BaseHTTPAdapter


class TestBaseHTTPAdapter:
    def _make_http(self) -> BaseHTTPAdapter:
        return BaseHTTPAdapter(
            provider_name="openrouter",
            api_key="key",
            base_url="https://example.com",
        )

    @patch("app.integrations.llm.http.OpenAI")
    def test_init(self, mock_openai):
        mock_client = Mock()
        mock_openai.return_value = mock_client

        http = self._make_http()

        assert http.provider == "openrouter"
        assert http.api_key == "key"
        assert http.base_url == "https://example.com"
        mock_openai.assert_called_once()

    @patch("app.integrations.llm.http.OpenAI")
    def test_chat_completion_request(self, mock_openai):
        mock_client = Mock()
        mock_chat = Mock()
        mock_completions = Mock()
        mock_response = Mock()

        mock_client.chat = mock_chat
        mock_chat.completions = mock_completions
        mock_completions.create.return_value = mock_response

        mock_openai.return_value = mock_client

        http = self._make_http()
        http.client = mock_client

        payload = {
            "model": "gpt-3.5-turbo",
            "messages": [{"role": "user", "content": "Hello"}],
        }

        resp = http.request("POST", "/chat/completions", json_body=payload)

        mock_completions.create.assert_called_once_with(**payload)
        assert resp == mock_response

    @patch("app.integrations.llm.http.OpenAI")
    def test_chat_completion_streaming(self, mock_openai):
        mock_client = Mock()
        mock_chat = Mock()
        mock_completions = Mock()
        mock_stream = [Mock(), Mock()]

        mock_client.chat = mock_chat
        mock_chat.completions = mock_completions
        mock_completions.create.return_value = mock_stream

        mock_openai.return_value = mock_client

        http = self._make_http()
        http.client = mock_client

        payload = {
            "model": "gpt-3.5-turbo",
            "messages": [{"role": "user", "content": "Hello"}],
        }

        resp = http.request("POST", "/chat/completions", json_body=payload, stream=True)

        expected_payload = payload.copy()
        expected_payload["stream"] = True
        mock_completions.create.assert_called_once_with(**expected_payload)
        assert resp == mock_stream

    @patch("app.integrations.llm.http.OpenAI")
    def test_completion_request(self, mock_openai):
        mock_client = Mock()
        mock_completions = Mock()
        mock_response = Mock()

        mock_client.completions = mock_completions
        mock_completions.create.return_value = mock_response

        mock_openai.return_value = mock_client

        http = self._make_http()
        http.client = mock_client

        payload = {"model": "gpt-3.5-turbo", "prompt": "Hello"}

        resp = http.request("POST", "/completions", json_body=payload)

        mock_completions.create.assert_called_once_with(**payload)
        assert resp == mock_response

    @patch("app.integrations.llm.http.OpenAI")
    def test_get_request(self, mock_openai):
        mock_client = Mock()
        mock_client._client = Mock()
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"data": []}
        mock_client._client.get.return_value = mock_response
        mock_openai.return_value = mock_client

        http = self._make_http()
        http.client = mock_client

        resp = http.request("GET", "/models")

        assert resp is not None
        mock_client._client.get.assert_called_once()

    @patch("app.integrations.llm.http.OpenAI")
    def test_unsupported_method(self, mock_openai):
        mock_client = Mock()
        mock_openai.return_value = mock_client

        http = self._make_http()
        http.client = mock_client

        with pytest.raises(ValueError, match="Unsupported method PUT"):
            http.request("PUT", "/endpoint")

    def test_parse_json_with_json_method(self):
        class SimpleResponse:
            def json(self):
                return {"data": "test"}

        mock_resp = SimpleResponse()

        http = self._make_http()
        result = http.parse_json(mock_resp)

        assert result == {"data": "test"}

    def test_parse_json_with_data_attribute(self):
        class SimpleResponse:
            def __init__(self):
                self.data = {"data": "test"}

        mock_resp = SimpleResponse()

        http = self._make_http()
        result = http.parse_json(mock_resp)

        assert result == {"data": "test"}

    def test_parse_json_fallback(self):
        mock_resp = "raw data"

        http = self._make_http()
        result = http.parse_json(mock_resp)

        assert result == {"data": "raw data"}
