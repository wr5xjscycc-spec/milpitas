from __future__ import annotations

import pytest

from echomind.config import Settings
from echomind.llm import LLMRouter
from echomind.llm.providers import SelftrainedProvider


class TestSelftrainedProviderRouting:
    def test_provider_built_when_base_url_set(self) -> None:
        settings = Settings(
            llm_provider="selftrained",
            openrouter_api_key="sk-test",
        )
        object.__setattr__(settings, "llm_selftrained_base_url", "http://localhost:9999/v1")
        router = LLMRouter(settings=settings)
        provider = router._get_provider("selftrained")
        assert isinstance(provider, SelftrainedProvider)
        assert provider.base_url == "http://localhost:9999/v1"

    def test_provider_defaults_to_localhost(self) -> None:
        settings = Settings(
            llm_provider="selftrained",
            openrouter_api_key="sk-test",
        )
        router = LLMRouter(settings=settings)
        provider = router._get_provider("selftrained")
        assert isinstance(provider, SelftrainedProvider)
        assert provider.base_url == "http://localhost:11434/v1"


@pytest.mark.integration
class TestSelftrainedFallback:
    def test_unset_base_url_falls_back_to_openrouter(self) -> None:
        pytest.skip("fallback chain not yet wired")

    def test_503_falls_back_to_anthropic(self) -> None:
        pytest.skip("fallback chain not yet wired")
