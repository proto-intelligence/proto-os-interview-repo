# LLM Integration API

## Overview
Reusable, plug-and-play pattern for LLM integrations using OpenAI SDK with centralized error handling and streaming support.

**Why OpenAI SDK?** Most LLM providers (OpenAI, OpenRouter, Anthropic, etc.) support OpenAI-compatible APIs. The SDK provides built-in retries, timeouts, streaming, and error handling, eliminating the need for custom implementations.

## Architecture
```
app/integrations/llm/
├── __init__.py             # Public API exports
├── interfaces.py            # LLMProviderInterface abstract base
├── errors.py               # LLMError exception class
├── http.py                 # BaseHTTPAdapter (OpenAI SDK-based)
├── schemas.py              # Unified request/response models
├── factory.py              # Provider instantiation
├── adapters/openrouter.py  # OpenRouter implementation
└── tests/                  # Test suite
```

## Key Components

### Base HTTP Adapter
- **OpenAI SDK Integration**: Uses official OpenAI Python client
- **Automatic Retries**: Built-in retry logic via OpenAI SDK
- **Streaming Support**: Native streaming for chat completions
- **Error Handling**: Centralized via `LLMError`
- **Compatibility**: Maintains existing interface

### Provider Interface
```python
class LLMProviderInterface(ABC):
    @abstractmethod
    def completion(self, payload: CompletionRequest) -> CompletionResponse
    def chat_completion(self, payload: ChatCompletionRequest) -> ChatCompletionResponse
    def stream_chat_completion(self, payload: ChatCompletionRequest) -> Generator[Union[dict, ChatCompletionResponse], None, None]
    
    # Optional methods
    def get_generation(self, generation_id: str) -> GenerationResponse
    def list_models(self) -> List[str]
    def list_model_endpoints(self, model_id: str) -> List[str]
    def get_credits(self) -> dict
```

### Factory Pattern
```python
get_provider("openrouter") -> LLMProviderInterface
get_provider_with_fallback(["openrouter"]) -> LLMProviderInterface
```

## Usage

```python
from app.integrations.llm.factory import get_provider
from app.integrations.llm.schemas import ChatCompletionRequest, Message, Role

# Basic usage
client = get_provider("openrouter")
request = ChatCompletionRequest(
    model="openai/gpt-3.5-turbo",
    messages=[Message(role=Role.USER, content="Hello!")]
)
response = client.chat_completion(request)

# Streaming (OpenAI SDK native)
for chunk in client.stream_chat_completion(request):
    if hasattr(chunk, 'choices') and chunk.choices:
        content = chunk.choices[0].delta.content
        if content:
            print(content, end='', flush=True)
```

## Testing
```bash
PYTHONPATH=. ./.venv/bin/pytest app/integrations/llm/tests/
PYTHONPATH=. ./.venv/bin/pytest --cov=app.integrations.llm app/integrations.llm/tests/
```

## Migration
1. **Imports**: `app.integrations.openrouter.*` → `app.integrations.llm.*`
2. **Client**: `OpenRouterClient()` → `get_provider("openrouter")`
3. **Schemas**: Use `app.integrations.llm.schemas`
4. **Errors**: Catch `LLMError` instead of generic exceptions

## Adding New Providers
1. Implement `LLMProviderInterface`
2. Use `BaseHTTPAdapter` for HTTP operations
3. Add to factory `_create()` function
4. Write tests

## Current Status
- ✅ All task levels completed
- ✅ OpenRouter implemented with OpenAI SDK
- ✅ Native streaming support via OpenAI client
- ✅ Automatic retries and error handling
- ✅ Comprehensive test suite
- 🔄 Ready for OpenAI, Claude, Anthropic, etc.

## Quick Start
```bash
uv venv && source .venv/bin/activate
uv sync
echo "OPENROUTER_API_KEY=your_key" > .env
uvicorn main:app --reload
```

**API Docs**: http://127.0.0.1:8000/docs

## What Changed
- **Before**: Custom HTTP adapter with manual rate limiting and retry logic
- **After**: OpenAI SDK integration with built-in retry, streaming, and error handling
- **Benefits**: More reliable, standardized, and maintainable HTTP operations
