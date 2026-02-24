# Proto OS — LLM API

A production-ready FastAPI backend for LLM integrations, built around provider-agnostic abstractions and SOLID principles. Currently backed by [OpenRouter](https://openrouter.ai), but designed so swapping providers requires adding a new adapter and changing a single line in the DI container.

---

## Table of Contents

- [Architecture](#architecture)
- [Project Structure](#project-structure)
- [Quick Start](#quick-start)
- [Configuration](#configuration)
- [API Reference](#api-reference)
- [WebSocket Protocol](#websocket-protocol)
- [Adding a New LLM Provider](#adding-a-new-llm-provider)
- [Testing](#testing)
- [Design Decisions](#design-decisions)

---

## Architecture

The codebase is organised into four layers, each with a single responsibility:

```
HTTP request
     │
     ▼
┌─────────────────────────────┐
│   API Layer (router.py)     │  Thin HTTP/WS handlers. Validates input,
│   src/api/llm/              │  calls consumer, returns response.
└─────────────────────────────┘
              │
              ▼
┌─────────────────────────────┐
│ Consumer (consumer.py)      │  Orchestrates all LLM operations.
│ src/core/llm/               │  Routers never call the interface directly.
└─────────────────────────────┘
              │
              ▼
┌─────────────────────────────┐
│ LLMInterface (interface.py) │  Abstract boundary. Domain code depends
│ src/core/llm/               │  only on this contract, never on providers.
└─────────────────────────────┘
              │
              ▼
┌─────────────────────────────┐
│  Adapter (services/llm.py)  │  Translates domain schemas ↔ wire format.
│  src/infrastructure/        │  Only file that imports from integrations/.
└─────────────────────────────┘
              │
              ▼
┌─────────────────────────────┐
│  OpenRouter Client          │  Raw async HTTP client. Knows nothing about
│  integrations/openrouter/   │  the application domain.
└─────────────────────────────┘
```

**Dependency flow:** Every layer depends only on the layer above it via interfaces. The DI container wires everything together at startup — no layer constructs its own dependencies.

---

## Project Structure

```
python-api/
├── integrations/
│   └── openrouter/
│       ├── client.py        # Async HTTP client for OpenRouter API
│       ├── models.py        # Pydantic wire-format models (request/response)
│       ├── exceptions.py    # Typed provider exceptions
│       └── __init__.py
│
├── src/
│   ├── api/
│   │   └── llm/
│   │       ├── router.py    # FastAPI route definitions
│   │       ├── schemas.py   # API-layer Pydantic schemas
│   │       └── exceptions.py# Exception → HTTP status mapping
│   │
│   ├── config/
│   │   ├── base.py          # Pydantic settings (reads from .env)
│   │   └── dependency_injection/
│   │       └── container.py # DI container — wires the full object graph
│   │
│   ├── core/
│   │   └── llm/
│   │       ├── interface.py # LLMInterface ABC — the provider boundary
│   │       ├── schemas.py   # Provider-agnostic domain types
│   │       └── consumer.py  # ChatCompletionConsumer — orchestration logic
│   │
│   ├── infrastructure/
│   │   └── services/
│   │       └── llm.py       # OpenRouterLLMService implements LLMInterface
│   │
│   └── utils/
│       └── logger.py
│
├── tests/
│   ├── conftest.py          # Shared fixtures
│   └── unit/
│       ├── api/             # Router + exception handler tests
│       ├── core/            # Consumer tests
│       ├── integrations/    # OpenRouterClient tests (respx mocks)
│       └── services/        # OpenRouterLLMService tests
│
├── main.py                  # App entry point
├── pyproject.toml
└── pytest.ini
```

---

## Quick Start

### Prerequisites

- Python 3.11+
- Poetry
- An [OpenRouter API key](https://openrouter.ai/keys)

### Install

```bash
cd python-api
poetry install
```

### Configure

```bash
cp .env.example .env
# Edit .env and set OPENROUTER_API_KEY
```

### Run

```bash
poetry run uvicorn main:app --reload
```

The API is now available at `http://localhost:8000`. Interactive docs at `http://localhost:8000/docs`.

---

## Configuration

All settings are read from environment variables or a `.env` file at startup. Pydantic validates types immediately so misconfiguration fails fast.

| Variable | Required | Default | Description |
|---|---|---|---|
| `OPENROUTER_API_KEY` | **Yes** | — | OpenRouter API key |
| `OPENROUTER_DEFAULT_MODEL` | No | `openai/gpt-4o-mini` | Fallback model when none is specified by the caller |
| `OPENROUTER_TIMEOUT` | No | `60.0` | HTTP timeout in seconds |
| `APP_ENV` | No | `development` | Environment name |
| `DEBUG` | No | `false` | Enable debug mode |

---

## API Reference

All LLM endpoints are prefixed with `/llm`. Interactive docs available at `/docs`.

### `POST /llm/chat`

Blocking chat completion. Returns the full response at once.

**Request:**
```json
{
  "messages": [
    { "role": "system", "content": "You are a helpful assistant." },
    { "role": "user",   "content": "Hello!" }
  ],
  "model": "openai/gpt-4o",
  "temperature": 0.7,
  "max_tokens": 512
}
```
`model` is optional — omit to use `OPENROUTER_DEFAULT_MODEL`.

**Response:**
```json
{
  "id": "gen-abc123",
  "model": "openai/gpt-4o",
  "content": "Hello! How can I help you today?",
  "finish_reason": "stop",
  "prompt_tokens": 20,
  "completion_tokens": 12,
  "total_tokens": 32
}
```

---

### `POST /llm/chat/stream`

Streaming chat completion via Server-Sent Events. Each event is a JSON-encoded chunk.

**Request:** Same shape as `/llm/chat`.

**Response stream:**
```
data: {"id":"gen-abc","model":"openai/gpt-4o","delta":"Hello","finish_reason":null,"is_final":false}

data: {"id":"gen-abc","model":"openai/gpt-4o","delta":"!","finish_reason":"stop","is_final":false}

data: {"id":"gen-abc","model":"openai/gpt-4o","delta":"","finish_reason":"stop","is_final":true}
```

The final event always has `is_final: true` and an empty `delta`.

> **Note:** `finish_reason` is forwarded from the upstream provider and may appear on the penultimate chunk before the synthetic `is_final: true` sentinel. Always use `is_final` — not `finish_reason` — to detect stream completion.

---

### `POST /llm/chat/schema`

Chat completion with a structured JSON output. The model response is constrained to the provided JSON Schema.

**Request:**
```json
{
  "model": "openai/gpt-4o",
  "messages": [{ "role": "user", "content": "Extract the name and age." }],
  "schema": {
    "type": "object",
    "properties": {
      "name": { "type": "string" },
      "age":  { "type": "integer" }
    },
    "required": ["name", "age"]
  }
}
```

`model` and `schema` are both **required** for this endpoint — structured outputs are model-specific.

---

### `POST /llm/completions`

Legacy-style text completion (non-chat). Maps to the provider's `/completions` endpoint.

**Request:**
```json
{
  "prompt": "Once upon a time",
  "model": "openai/gpt-4o",
  "max_tokens": 100
}
```

**Response:**
```json
{
  "id": "cmpl-xyz",
  "model": "openai/gpt-4o",
  "text": "...there was a kingdom...",
  "finish_reason": "stop",
  "prompt_tokens": 5,
  "completion_tokens": 20,
  "total_tokens": 25
}
```

---

### `GET /llm/models`

List all models available through the configured provider.

**Response:**
```json
{
  "data": [
    { "id": "openai/gpt-4o", "name": "GPT-4o", "context_length": 128000 },
    { "id": "anthropic/claude-3-5-sonnet", "name": "Claude 3.5 Sonnet" }
  ]
}
```

---

### `GET /llm/models/endpoints?model_id=openai/gpt-4o`

List available inference endpoints (providers) for a specific model.

---

### `GET /llm/generations?generation_id=<id>`

Fetch cost and token-usage metadata for a completed generation. The `id` is returned in any chat/completion response.

---

### `GET /llm/credits`

Return the current credit balance for the configured API key.

---

### `GET /health`

Health check.

```json
{ "status": "ok" }
```

---

### Error Responses

All errors return a JSON body with a `detail` field:

```json
{ "detail": "Invalid or missing API key." }
```

| HTTP Status | Cause |
|---|---|
| `401` | Invalid or missing `OPENROUTER_API_KEY` |
| `400` | Missing required field (e.g. `model` or `schema` on `/llm/chat/schema`) |
| `422` | Request body failed validation |
| `429` | Provider rate limit exceeded |
| `504` | Request timed out |
| `502` | Upstream provider error (status forwarded when available) |

---

## WebSocket Protocol

Connect to `ws://localhost:8000/llm/ws/chat` for streaming chat over a persistent connection. The connection maintains conversation history for multi-turn exchanges.

### Frames

**Keepalive:**
```json
// Client → Server
{ "event": "ping" }

// Server → Client
{ "event": "pong" }
```

**Streaming chat message:**
```json
// Client → Server
{
  "event": "chat.message",
  "message": "What's the capital of France?",
  "model": "openai/gpt-4o",
  "stream": true,
  "temperature": 0.7
}

// Server → Client (multiple chunks)
{ "event": "chat.chunk", "id": "gen-1", "model": "openai/gpt-4o", "content": "Paris", "is_final": false }
{ "event": "chat.chunk", "id": "gen-1", "model": "openai/gpt-4o", "content": ".",     "is_final": false }
{ "event": "chat.chunk", "id": "gen-1", "model": "openai/gpt-4o", "content": "",      "is_final": true  }
```

**Non-streaming chat message:**
```json
// Client → Server
{ "event": "chat.message", "message": "Hello", "stream": false }

// Server → Client
{ "event": "chat.response", "id": "gen-2", "model": "openai/gpt-4o", "content": "Hello! How can I help?" }
```

**Error:**
```json
{ "event": "error", "error": "message field is required." }
```

---

## Adding a New LLM Provider

The architecture is designed so that adding a provider touches exactly four files:

1. **Create the client** — `integrations/<provider>/client.py`  
   An async HTTP client that speaks the provider's wire format. Use `integrations/openrouter/client.py` as a reference.

2. **Create the adapter** — `src/infrastructure/services/<provider>.py`  
   Implement `LLMInterface` — translate between domain schemas (`ChatRequest`, `ChatResponse`, `StreamChunk`) and the provider's wire format. This is the only file that imports from your new `integrations/` directory.

3. **Swap the container** — `src/config/dependency_injection/container.py`  
   Replace the `llm_service` provider singleton with your new service. Nothing else in the codebase changes.

4. **Write tests** — mirror `tests/unit/services/test_openrouter_llm_service.py`.

```python
# container.py — the only change needed to switch providers
llm_service = providers.Singleton(
    MyNewProviderLLMService,   # was OpenRouterLLMService
    client=my_new_client,
)
```

---

## Testing

The test suite has no external dependencies — all HTTP calls are intercepted and no real API keys are required.

### Run all tests

```bash
pytest
```

### Run a specific layer

```bash
pytest tests/unit/integrations/   # OpenRouterClient (respx HTTP mocks)
pytest tests/unit/services/       # OpenRouterLLMService (AsyncMock client)
pytest tests/unit/core/           # ChatCompletionConsumer (AsyncMock interface)
pytest tests/unit/api/            # Router + exception handlers (TestClient)
```

### Test dependencies

```bash
poetry add --group dev pytest-mock respx pytest-asyncio
```

### How the layers are isolated

| Layer | Mock strategy |
|---|---|
| `integrations/` client | `respx` intercepts all `httpx` calls at the transport level |
| `services/` adapter | `AsyncMock(spec=OpenRouterClient)` — no HTTP |
| `core/` consumer | `AsyncMock(spec=LLMInterface)` — no provider code |
| `api/` router | FastAPI `dependency_overrides` swaps the injected consumer |

The router dependency override uses the exact `Provide[...]` object instance from `InjectConsumer`'s `Annotated` metadata — this is required because `dependency-injector` resolves providers by object identity, not by type:

```python
# From tests/unit/api/test_router.py
depends_obj = typing.get_args(InjectConsumer)[1]
override_key = depends_obj.dependency   # the exact Provide[...] instance
app.dependency_overrides[override_key] = lambda: mock_consumer
```

---

## Design Decisions

**Why `dependency-injector` instead of FastAPI's built-in `Depends`?**  
FastAPI's DI is request-scoped and closure-based. `dependency-injector` gives us a container with explicit singleton lifetimes, provider overrides in tests without monkey-patching, and a single place to see the entire object graph.

**Why `from __future__ import annotations` is banned in `router.py` and `schemas.py`?**  
That import makes all type annotations lazy `ForwardRef` strings. When `@inject` wraps route functions, FastAPI/Pydantic tries to resolve those annotations for OpenAPI schema generation — lazy refs cause `PydanticUserError`. The restriction is scoped only to files FastAPI inspects; all other files use `from __future__ import annotations` freely.

**Why is `ChatCompletionConsumer` a separate class rather than calling `LLMInterface` directly from routes?**  
Routers are transport concerns (HTTP status codes, headers, SSE format). Business logic (request construction, parameter defaults, streaming lifecycle) belongs in the consumer. This also means WebSocket and HTTP handlers share identical orchestration code with no duplication.

**Why relative imports inside `integrations/openrouter/`?**  
Using absolute imports like `from integrations.openrouter.exceptions import ...` inside the package re-enters `__init__.py` while it is still being initialised, causing a circular import. Relative imports (`from .exceptions import ...`) bypass `__init__.py` entirely. The public re-exports in `__init__.py` remain unchanged.