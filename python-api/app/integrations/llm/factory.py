from typing import List

from app.core.config import settings
from app.core.logger import get_logger
from .interfaces import LLMProviderInterface
from .adapters.openrouter import OpenRouterAdapter

logger = get_logger(__name__)


def _create(name: str, **opts) -> LLMProviderInterface:
    if name == "openrouter":
        api_key = settings.OPENROUTER_API_KEY
        if not api_key:
            raise ValueError("Missing OPENROUTER_API_KEY")
        return OpenRouterAdapter(api_key=api_key, **opts)
    raise ValueError(f"Unsupported provider: {name}")


def get_provider(name: str, **opts) -> LLMProviderInterface:
    provider = _create(name, **opts)
    logger.debug(f"Created LLM provider: {name}")
    return provider


def get_provider_with_fallback(candidates: List[str], **opts) -> LLMProviderInterface:
    errors: list[str] = []
    for name in candidates:
        try:
            return get_provider(name, **opts)
        except Exception as e:
            errors.append(f"{name}: {e}")
            logger.warning(f"Provider {name} failed to initialize: {e}")
            continue
    raise RuntimeError(f"No providers available. Tried: {', '.join(errors)}")
