import pytest
from unittest.mock import patch

from app.integrations.llm.factory import get_provider, get_provider_with_fallback
from app.integrations.llm.adapters.openrouter import OpenRouterAdapter


class TestFactory:
    @patch("app.integrations.llm.factory.settings")
    def test_get_provider_openrouter(self, mock_settings):
        mock_settings.OPENROUTER_API_KEY = "k"
        provider = get_provider("openrouter")
        assert isinstance(provider, OpenRouterAdapter)

    @patch("app.integrations.llm.factory.settings")
    def test_get_provider_missing_key(self, mock_settings):
        mock_settings.OPENROUTER_API_KEY = None
        with pytest.raises(ValueError):
            get_provider("openrouter")

    @patch("app.integrations.llm.factory.settings")
    def test_get_provider_with_fallback_first_ok(self, mock_settings):
        mock_settings.OPENROUTER_API_KEY = "k"
        p = get_provider_with_fallback(["openrouter"])  # only one, OK
        assert isinstance(p, OpenRouterAdapter)

    @patch("app.integrations.llm.factory.settings")
    def test_get_provider_with_fallback_all_fail(self, mock_settings):
        mock_settings.OPENROUTER_API_KEY = None
        with pytest.raises(RuntimeError):
            get_provider_with_fallback(["openrouter"])
