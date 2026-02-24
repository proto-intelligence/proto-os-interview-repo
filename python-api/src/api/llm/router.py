"""
LLM API router.

Exposes:
    POST /llm/completions              — text completion
    POST /llm/chat                     — blocking chat completion
    POST /llm/chat/stream              — streaming chat completion (SSE)
    POST /llm/chat/schema              — structured output chat completion
    GET  /llm/generations              — fetch generation metadata by ID
    GET  /llm/models                   — list available models
    GET  /llm/models/endpoints         — list endpoints for a specific model
    GET  /llm/credits                  — account credit balance
    WS   /llm/ws/chat                  — streaming chat over WebSocket

NOTE: Do NOT add `from __future__ import annotations` to this file.
That import makes all annotations lazy ForwardRefs, which breaks
Pydantic's schema generation when combined with FastAPI + @inject.
"""
from typing import Annotated, AsyncGenerator

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Body, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse, StreamingResponse
from starlette import status

from src.api.llm.schemas import (
    ChatCompletionRequestSchema,
    ChatCompletionResponseSchema,
    CompletionRequestSchema,
    CompletionResponseSchema,
    GenerationResponseSchema,
    WSIncomingMessage,
    WSOutgoingMessage,
)
from src.config.dependency_injection.container import Container
from src.core.llm.consumer import ChatCompletionConsumer
from src.utils.logger import get_logger

logger = get_logger()

router = APIRouter(prefix="/llm", tags=["LLM"])

# ---------------------------------------------------------------------------
# Annotated dependency aliases — avoids @inject mangling FastAPI's signature
# inspection before Pydantic can resolve types for OpenAPI schema generation.
# ---------------------------------------------------------------------------
InjectConsumer = Annotated[ChatCompletionConsumer, Depends(Provide[Container.chat_consumer])]
InjectContainer = Annotated[Container, Depends(Provide[Container])]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _resolve_model(requested: str | None, container: Container) -> str:
    """Return the requested model or fall back to the configured default."""
    if requested:
        return requested
    return container.config().OPENROUTER_DEFAULT_MODEL


# ---------------------------------------------------------------------------
# Text completion
# ---------------------------------------------------------------------------


@router.post(
    "/completions",
    response_model=CompletionResponseSchema,
    summary="Text completion",
    status_code=status.HTTP_200_OK,
)
@inject
async def create_completion(
    body: Annotated[CompletionRequestSchema, Body()],
    consumer: InjectConsumer,
    container: InjectContainer,
) -> CompletionResponseSchema:
    """
    Legacy-style text completion (non-chat).

    Maps to POST /completions on the provider.
    """
    model = _resolve_model(body.model, container)
    response = await consumer.complete(
        messages=[{"role": "user", "content": body.prompt}],
        model=model,
        temperature=body.temperature,
        max_tokens=body.max_tokens,
    )
    return CompletionResponseSchema(
        id=response.id,
        model=response.model,
        text=response.content,
        finish_reason=response.finish_reason,
        prompt_tokens=response.prompt_tokens,
        completion_tokens=response.completion_tokens,
        total_tokens=response.total_tokens,
    )


# ---------------------------------------------------------------------------
# Chat completion — blocking
# ---------------------------------------------------------------------------


@router.post(
    "/chat",
    response_model=ChatCompletionResponseSchema,
    summary="Blocking chat completion",
    status_code=status.HTTP_200_OK,
)
@inject
async def create_chat_completion(
    body: Annotated[ChatCompletionRequestSchema, Body()],
    consumer: InjectConsumer,
    container: InjectContainer,
) -> ChatCompletionResponseSchema:
    """
    Send a chat completion request and receive the full response at once.

    Leave ``model`` empty to use the server-configured default.
    """
    model = _resolve_model(body.model, container)
    messages = [m.model_dump() for m in body.messages]

    response = await consumer.complete(
        messages=messages,
        model=model,
        temperature=body.temperature,
        max_tokens=body.max_tokens,
        extra=body.extra,
    )
    return ChatCompletionResponseSchema(
        id=response.id,
        model=response.model,
        content=response.content,
        finish_reason=response.finish_reason,
        prompt_tokens=response.prompt_tokens,
        completion_tokens=response.completion_tokens,
        total_tokens=response.total_tokens,
    )


# ---------------------------------------------------------------------------
# Chat completion — SSE streaming
# ---------------------------------------------------------------------------


@router.post(
    "/chat/stream",
    summary="Streaming chat completion (SSE)",
    status_code=status.HTTP_200_OK,
)
@inject
async def stream_chat_completion(
    body: Annotated[ChatCompletionRequestSchema, Body()],
    consumer: InjectConsumer,
    container: InjectContainer,
) -> StreamingResponse:
    """
    Stream a chat completion response as Server-Sent Events.

    Each event is a JSON-encoded :class:`StreamChunk`.
    The final event has ``is_final: true``.
    """
    model = _resolve_model(body.model, container)
    messages = [m.model_dump() for m in body.messages]

    async def event_generator() -> AsyncGenerator[str, None]:
        try:
            async for chunk in consumer.stream(
                messages=messages,
                model=model,
                temperature=body.temperature,
                max_tokens=body.max_tokens,
                extra=body.extra,
            ):
                payload = chunk.model_dump_json()
                yield f"data: {payload}\n\n"
                if chunk.is_final:
                    break
        except Exception as exc:
            logger.error("SSE stream error: %s", exc, exc_info=True)
            yield "data: {\"error\": \"stream interrupted\"}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


# ---------------------------------------------------------------------------
# Chat completion — structured output
# ---------------------------------------------------------------------------


@router.post(
    "/chat/schema",
    response_model=ChatCompletionResponseSchema,
    summary="Structured output chat completion",
    status_code=status.HTTP_200_OK,
)
@inject
async def structured_chat_completion(
    body: Annotated[ChatCompletionRequestSchema, Body()],
    consumer: InjectConsumer,
    container: InjectContainer,
) -> ChatCompletionResponseSchema:
    """
    Chat completion with a JSON Schema constraint on the response format.

    Pass a JSON Schema object in the ``schema`` field of the request body.
    The model will return a response that conforms to that schema.

    Requires ``model`` to be set explicitly — structured outputs are
    model-specific and the default may not support the feature.
    """
    if not body.model:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="model must be specified explicitly for structured output requests.",
        )
    if not body.schema_:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="schema field is required for structured output requests.",
        )

    messages = [m.model_dump() for m in body.messages]

    response = await consumer.complete(
        messages=messages,
        model=body.model,
        temperature=body.temperature,
        max_tokens=body.max_tokens,
        response_schema=body.schema_,
        extra=body.extra,
    )
    return ChatCompletionResponseSchema(
        id=response.id,
        model=response.model,
        content=response.content,
        finish_reason=response.finish_reason,
        prompt_tokens=response.prompt_tokens,
        completion_tokens=response.completion_tokens,
        total_tokens=response.total_tokens,
    )


# ---------------------------------------------------------------------------
# Generation metadata
# ---------------------------------------------------------------------------


@router.get(
    "/generations",
    response_model=GenerationResponseSchema,
    summary="Get generation metadata",
    status_code=status.HTTP_200_OK,
)
@inject
async def get_generation(
    consumer: InjectConsumer,
    generation_id: str = Query(..., description="Generation ID returned by a completion call."),
) -> GenerationResponseSchema:
    """
    Fetch cost and token-usage metadata for a completed generation.
    """
    result = await consumer.get_generation(generation_id)
    return GenerationResponseSchema(**result)


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------


@router.get(
    "/models",
    summary="List available models",
    status_code=status.HTTP_200_OK,
)
@inject
async def list_models(
    consumer: InjectConsumer,
):
    """Return the list of models available through the configured provider."""
    models = await consumer.list_models()
    return JSONResponse(content={"data": models})


@router.get(
    "/models/endpoints",
    summary="List endpoints for a model",
    status_code=status.HTTP_200_OK,
)
@inject
async def list_model_endpoints(
    consumer: InjectConsumer,
    model_id: str = Query(..., description="Model identifier e.g. 'openai/gpt-4o'"),
):
    """Return the available endpoints (providers) for a specific model."""
    endpoints = await consumer.list_model_endpoints(model_id)
    return JSONResponse(content={"data": endpoints})


# ---------------------------------------------------------------------------
# Credits
# ---------------------------------------------------------------------------


@router.get(
    "/credits",
    summary="Get account credit balance",
    status_code=status.HTTP_200_OK,
)
@inject
async def get_credits(
    consumer: InjectConsumer,
):
    """Return the current credit / quota balance for the API key in use."""
    credits = await consumer.get_credits()
    return JSONResponse(content=credits)


# ---------------------------------------------------------------------------
# WebSocket — streaming chat
# ---------------------------------------------------------------------------


@router.websocket("/ws/chat")
@inject
async def ws_chat(
    websocket: WebSocket,
    consumer: InjectConsumer,
    container: InjectContainer,
) -> None:
    """
    Streaming chat completion over WebSocket.

    Frame protocol
    --------------
    Client sends::

        {"event": "chat.message", "message": "Hello!", "model": "openai/gpt-4o", "stream": true}

    Server sends (streaming)::

        {"event": "chat.chunk", "id": "...", "model": "...", "content": "Hello", "is_final": false}
        {"event": "chat.chunk", "id": "...", "model": "...", "content": "",      "is_final": true}

    Server sends (non-streaming)::

        {"event": "chat.response", "id": "...", "model": "...", "content": "Hello!"}

    Keepalive::

        client → {"event": "ping"}
        server → {"event": "pong"}
    """
    await websocket.accept()
    logger.info("WebSocket /llm/ws/chat connected")

    history: list[dict[str, str]] = []

    try:
        while True:
            raw = await websocket.receive_text()

            try:
                frame = WSIncomingMessage.model_validate_json(raw)
            except ValidationError:
                 await websocket.send_text(
                     WSOutgoingMessage(
                         event="error",
                         error="Invalid frame — expected JSON matching WSIncomingMessage.",
                     ).model_dump_json()
                 )
                 continue

            if frame.event == "ping":
                await websocket.send_text(WSOutgoingMessage(event="pong").model_dump_json())
                continue

            if frame.event == "chat.message":
                if not frame.message:
                    await websocket.send_text(
                        WSOutgoingMessage(event="error", error="message field is required.").model_dump_json()
                    )
                    continue

                history.append({"role": "user", "content": frame.message})
                model = _resolve_model(frame.model, container)

                if frame.stream:
                    accumulated = []
                    async for chunk in consumer.stream(
                        messages=history,
                        model=model,
                        temperature=frame.temperature,
                        max_tokens=frame.max_tokens,
                    ):
                        await websocket.send_text(
                            WSOutgoingMessage(
                                event="chat.chunk",
                                id=chunk.id,
                                model=chunk.model,
                                content=chunk.delta,
                                is_final=chunk.is_final,
                            ).model_dump_json()
                        )
                        if not chunk.is_final:
                            accumulated.append(chunk.delta)
                        if chunk.is_final:
                            break
                    history.append({"role": "assistant", "content": "".join(accumulated)})
                else:
                    response = await consumer.complete(
                        messages=history,
                        model=model,
                        temperature=frame.temperature,
                        max_tokens=frame.max_tokens,
                    )
                    history.append({"role": "assistant", "content": response.content})
                    await websocket.send_text(
                        WSOutgoingMessage(
                            event="chat.response",
                            id=response.id,
                            model=response.model,
                            content=response.content,
                        ).model_dump_json()
                    )
                continue

            await websocket.send_text(
                WSOutgoingMessage(event="error", error=f"Unknown event: {frame.event}").model_dump_json()
            )

    except WebSocketDisconnect:
        logger.info("WebSocket /llm/ws/chat disconnected")
    except Exception as exc:
        logger.error("WebSocket error: %s", exc, exc_info=True)
        try:
            await websocket.send_text(
                WSOutgoingMessage(event="error", error="Internal server error.").model_dump_json()
            )
        except Exception:
            pass