from typing import Optional, Dict, Any

from openai import OpenAI

from app.core.logger import get_logger
from .errors import LLMError


class BaseHTTPAdapter:
    def __init__(
        self,
        provider_name: str,
        api_key: str,
        base_url: str,
    ) -> None:
        self.provider = provider_name
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.logger = get_logger(self.__class__.__name__)

        self.client = OpenAI(
            api_key=api_key, base_url=base_url, max_retries=3, timeout=30.0
        )

    def request(
        self,
        method: str,
        path: str,
        *,
        json_body: Optional[Dict[str, Any]] = None,
        stream: bool = False,
    ) -> object:
        if method.upper() not in ["POST", "GET"]:
            raise ValueError(f"Unsupported method {method}")

        try:
            if method.upper() == "POST":
                if path == "/chat/completions":
                    payload = json_body.copy() if json_body else {}
                    if stream:
                        payload["stream"] = True
                    return self.client.chat.completions.create(**payload)
                if path == "/completions":
                    payload = json_body.copy() if json_body else {}
                    if stream:
                        payload["stream"] = True
                    return self.client.completions.create(**payload)
                return self._raw_request(method, path)

            return self._raw_request(method, path)
        except Exception as e:
            raise LLMError(self.provider, f"request failed: {e}", raw_response=str(e))

    def _raw_request(
        self,
        method: str,
        path: str,
    ) -> object:
        try:
            if method.upper() != "GET":
                raise ValueError(f"Unsupported method {method} for raw requests")

            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            }

            response = self.client._client.get(
                f"{self.base_url}{path}", headers=headers
            )

            if response.status_code >= 400:
                error_data = response.json() if response.status_code != 204 else {}
                error_message = (
                    error_data.get("error", {}).get("message")
                    or f"HTTP {response.status_code}"
                )
                raise LLMError(
                    self.provider,
                    error_message,
                    status_code=response.status_code,
                    raw_response=error_data,
                )

            return self._create_mock_response(response.json())
        except LLMError:
            raise
        except Exception as e:
            raise LLMError(
                self.provider, f"raw request failed: {e}", raw_response=str(e)
            )

    def _create_mock_response(self, data: Any) -> object:
        class MockResponse:
            def __init__(self, data):
                self.data = data
                self.status_code = 200
                self.text = str(data)

            def json(self):
                if isinstance(self.data, dict):
                    return self.data
                return {"data": self.data}

            def raise_for_status(self):
                pass

        return MockResponse(data)

    @staticmethod
    def parse_json(resp: object) -> Dict[str, Any]:
        try:
            if hasattr(resp, "model_dump"):
                return resp.model_dump()
            if hasattr(resp, "dict"):
                return resp.dict()
            if hasattr(resp, "json") and callable(getattr(resp, "json")):
                return resp.json()
            if hasattr(resp, "data"):
                return resp.data
            if hasattr(resp, "__dict__"):
                return resp.__dict__
            return {"data": str(resp)}
        except Exception as e:
            raise LLMError(
                "unknown", f"failed to parse response: {e}", raw_response=str(resp)
            )
