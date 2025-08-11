from fastapi import APIRouter, HTTPException, Path, Query
from fastapi.responses import StreamingResponse
from typing import Generator
import json

from app.integrations.llm.factory import get_provider
from app.integrations.llm.schemas import (
    CompletionRequest,
    CompletionResponse,
    ChatCompletionRequest,
    ChatCompletionResponse,
    GenerationResponse,
)
from app.integrations.llm.errors import LLMError

router = APIRouter()

client = get_provider("openrouter")


@router.post("/completions", response_model=CompletionResponse, tags=["OpenRouter"])
def completion(payload: CompletionRequest):
    try:
        return client.completion(payload)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/chat/completions", response_model=ChatCompletionResponse, tags=["OpenRouter"]
)
def chat_completion(payload: ChatCompletionRequest):
    try:
        if payload.stream:

            def event_generator() -> Generator[str, None, None]:
                for chunk in client.stream_chat_completion(payload):
                    if hasattr(chunk, "model_dump_json"):
                        payload_str = chunk.model_dump_json()
                    else:
                        payload_str = json.dumps(chunk)
                    yield f"data: {payload_str}\n\n"

            return StreamingResponse(event_generator(), media_type="text/event-stream")
        return client.chat_completion(payload)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/generations", response_model=GenerationResponse, tags=["OpenRouter"])
def get_generation(generation_id: str = Query(..., description="ID of the generation")):
    try:
        return client.get_generation(generation_id)
    except LLMError as llm_err:
        if llm_err.status_code == 404 or "404" in str(llm_err):
            raise HTTPException(
                status_code=404, detail=f"Generation ID '{generation_id}' not found."
            )
        else:
            raise HTTPException(
                status_code=llm_err.status_code or 500, detail=llm_err.message
            )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/models", response_model=list[str], tags=["OpenRouter"])
def list_models():
    try:
        return client.list_models()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/models/endpoints", response_model=list[dict], tags=["OpenRouter"])
def list_model_endpoints(model_id: str = Query(..., description="Model identifier")):
    try:
        endpoints = client.list_model_endpoints(model_id)
        return endpoints
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/credits", tags=["OpenRouter"])
def get_credits():
    try:
        return client.get_credits()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
