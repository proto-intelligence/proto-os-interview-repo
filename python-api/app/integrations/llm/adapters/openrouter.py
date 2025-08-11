from typing import Generator, Union

from app.integrations.llm.schemas import (
    CompletionRequest,
    CompletionResponse,
    ChatCompletionRequest,
    ChatCompletionResponse,
    GenerationResponse,
    StreamResponse,
)
from ..interfaces import LLMProviderInterface
from ..http import BaseHTTPAdapter
from openai.types.chat import ChatCompletionChunk


class OpenRouterAdapter(LLMProviderInterface):
    def __init__(
        self, api_key: str, base_url: str = "https://openrouter.ai/api/v1", **opts
    ) -> None:
        self.http = BaseHTTPAdapter(
            provider_name="openrouter", api_key=api_key, base_url=base_url, **opts
        )

    def completion(self, payload: CompletionRequest) -> CompletionResponse:
        resp = self.http.request(
            "POST", "/completions", json_body=payload.model_dump(exclude_none=True)
        )
        data = self.http.parse_json(resp)
        return CompletionResponse(**data)

    def chat_completion(self, payload: ChatCompletionRequest) -> ChatCompletionResponse:
        resp = self.http.request(
            "POST", "/chat/completions", json_body=payload.model_dump(exclude_none=True)
        )
        data = self.http.parse_json(resp)
        return ChatCompletionResponse(**data)

    def stream_chat_completion(
        self, payload: ChatCompletionRequest
    ) -> Generator[Union[StreamResponse, dict], None, None]:
        resp = self.http.request(
            "POST",
            "/chat/completions",
            json_body=payload.model_dump(exclude_none=True),
            stream=True,
        )

        for chunk in resp:
            if isinstance(chunk, ChatCompletionChunk):
                chunk_data = {
                    "id": getattr(chunk, "id", None),
                    "object": getattr(chunk, "object", None),
                    "created": getattr(chunk, "created", None),
                    "model": getattr(chunk, "model", None),
                    "choices": [],
                }
                for choice in chunk.choices or []:
                    delta_role = getattr(getattr(choice, "delta", None), "role", None)
                    delta_content = getattr(
                        getattr(choice, "delta", None), "content", None
                    )
                    choice_data = {
                        "index": getattr(choice, "index", 0),
                        "delta": {"role": delta_role, "content": delta_content},
                        "finish_reason": getattr(choice, "finish_reason", None),
                    }
                    chunk_data["choices"].append(choice_data)
                try:
                    yield StreamResponse(**chunk_data)
                except Exception:
                    yield chunk_data
                continue

            if hasattr(chunk, "choices") and chunk.choices:
                chunk_data = {
                    "id": getattr(chunk, "id", None),
                    "object": getattr(chunk, "object", None),
                    "created": getattr(chunk, "created", None),
                    "model": getattr(chunk, "model", None),
                    "choices": [],
                }

                for choice in chunk.choices:
                    choice_data = {
                        "index": getattr(choice, "index", 0),
                        "delta": {
                            "role": getattr(
                                getattr(choice, "delta", None), "role", None
                            ),
                            "content": getattr(
                                getattr(choice, "delta", None), "content", None
                            ),
                        },
                        "finish_reason": getattr(choice, "finish_reason", None),
                    }
                    chunk_data["choices"].append(choice_data)

                try:
                    yield StreamResponse(**chunk_data)
                except Exception:
                    yield chunk_data

    def get_generation(self, generation_id: str) -> GenerationResponse:
        resp = self.http.request("GET", f"/generation?id={generation_id}")
        data = self.http.parse_json(resp)
        payload = data.get("data", data)
        return GenerationResponse(**payload)

    def list_models(self) -> list[str]:
        resp = self.http.request("GET", "/models")
        data = self.http.parse_json(resp)
        return [m.get("id", "") for m in data.get("data", []) if m.get("id")]

    def list_model_endpoints(self, model_id: str) -> list[dict]:
        resp = self.http.request("GET", f"/models/{model_id}/endpoints")
        data = self.http.parse_json(resp)
        payload = data.get("data") or {}
        endpoints = payload.get("endpoints")
        if isinstance(endpoints, list):
            return endpoints
        return []

    def get_credits(self) -> dict:
        resp = self.http.request("GET", "/credits")
        return self.http.parse_json(resp)
