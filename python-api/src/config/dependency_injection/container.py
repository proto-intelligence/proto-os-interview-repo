from dependency_injector import containers, providers
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from contextlib import asynccontextmanager

from src.config.base import get_settings

# Import middlewares
# Placeholder for when middleware is implemented
# from src.infrastructure.middleware.auth import JWTAuthMiddleware
# from src.infrastructure.middleware.socket import WebSocketAuthMiddleware

# Import repository for db methods
# Placeholder for when an auth repository is implemented
# from src.infrastructure.repository.auth import AuthRepository

# Import clients
from integrations.openrouter.client import OpenRouterClient

# Import llm model, which will only be openrouter model for now


# Import servicies, llm service will be main service for any llm in which the llm type will be injected, openrouter in this instance
from src.infrastructure.services.llm import OpenRouterLLMService


# Import LLM interface from core which will be what will interact with the llm service so the http and socket consumer can interact with


# Import consumer for chat completion consumer, chat completion will be available for both http and websocket
from src.core.llm.consumer import ChatCompletionConsumer

# Import model schemas for llm if applicable and would be layered on provider, openrouter in this instance



class Container(containers.DeclarativeContainer):
    """
    DI container for creating factories and singletons used by services.
    """
    config = providers.Singleton(get_settings)

    # --- Database ---
    # db_engine = providers.Singleton(
    #     create_async_engine,
    #     providers.Callable(
    #         lambda cfg: cfg.SQLALCHEMY_DATABASE_URI.replace("postgresql://", "postgresql+asyncpg://"),
    #         config
    #     ),
    #     pool_size=20,
    #     max_overflow=10,
    #     pool_timeout=30,
    #     # pool_recycle=3600,
    #     pool_recycle=300, # reduce recycle time to 5 minutes
    #     pool_pre_ping=True,

    #     # Additional settings for stale connections
    #     connect_args={
    #         "timeout": 60,  # Connection timeout
    #         "command_timeout": 60,  # Command execution timeout
    #         "server_settings": {
    #             "application_name": "elle_fastapi",
    #             "jit": "off"
    #         }
    #     },
        
    #     # Reset connections on return to pool
    #     pool_reset_on_return='rollback',

    #     # Enable echo for debugging (disable in production)
    #     # echo=True,
    # )

    # session_factory = providers.Singleton(
    #     async_sessionmaker,
    #     bind=db_engine,
    #     expire_on_commit=False,
    #     class_=AsyncSession,

    #     autoflush=False,  # Don't auto-flush
    #     autocommit=False,  # Don't auto-commit
    # )

    # AsyncSession per request
    # Database Session Resource - Creates AsyncSession instances with automatic lifecycle management.
    # The Resource provider automatically closes sessions and returns connections to the pool, preventing connection leaks.
    # db_session = providers.Resource(
    #     lambda sf: sf(),
    #     session_factory
    # )

    # ------------------------------------------------------------------
    # OpenRouter client
    # Reads OPENROUTER_API_KEY from settings at construction time.
    # ------------------------------------------------------------------
    openrouter_client: providers.Singleton[OpenRouterClient] = providers.Singleton(
        OpenRouterClient,
        api_key=providers.Callable(lambda cfg: cfg.OPENROUTER_API_KEY, config),
        timeout=providers.Callable(lambda cfg: cfg.OPENROUTER_TIMEOUT, config),
    )

    # ------------------------------------------------------------------
    # LLM service  (concrete LLMInterface implementation)
    # To swap providers: replace this with e.g. OpenAILLMService(openai_client)
    # ------------------------------------------------------------------
    llm_service: providers.Singleton[OpenRouterLLMService] = providers.Singleton(
        OpenRouterLLMService,
        client=openrouter_client,
    )

    # ------------------------------------------------------------------
    # Consumer  (the single object routers and WS handlers interact with)
    # ------------------------------------------------------------------
    chat_consumer: providers.Singleton[ChatCompletionConsumer] = providers.Singleton(
        ChatCompletionConsumer,
        llm=llm_service,
    )

    