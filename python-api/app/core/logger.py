import logging
from logging import Logger

from app.core.config import settings


def _resolve_log_level() -> int:
    """
    Return logging level from settings or fallback to DEBUG/INFO by DEBUG flag.
    """

    if settings.LOG_LEVEL:
        return getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)
    return logging.DEBUG if settings.DEBUG else logging.INFO


def get_logger(name: str) -> Logger:
    """
    Get a configured logger with level from configuration.
    """

    level = _resolve_log_level()

    root_logger = logging.getLogger()
    if not root_logger.handlers:
        logging.basicConfig(
            level=level,
            format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        )
    else:
        root_logger.setLevel(level)

    logger = logging.getLogger(name)
    logger.setLevel(level)
    return logger
