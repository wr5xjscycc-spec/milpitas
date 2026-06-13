from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from echomind.llm import LLMTask
from echomind.llm.providers import AnthropicProvider


class TestAnthropicModelPrefixStripping:
    def setup_method(self) -> None:
        self.provider = AnthropicProvider(api_key="sk-test")

    @patch("anthropic.Anthropic")
    def test_strips_anthropic_prefix_before_sdk_call(
        self, mock_anthropic_cls: MagicMock
    ) -> None:
        mock_client = MagicMock()
        mock_anthropic_cls.return_value = mock_client
        mock_response = MagicMock()
        mock_response.content = []
        mock_response.usage = None
        mock_client.messages.create.return_value = mock_response

        self.provider.complete(
            task=LLMTask.TEACHER_SUMMARY,
            messages=[{"role": "user", "content": "hi"}],
            model="anthropic/claude-sonnet-4-6",
        )

        _, kwargs = mock_client.messages.create.call_args
        assert kwargs["model"] == "claude-sonnet-4-6"

    @patch("anthropic.Anthropic")
    def test_passes_through_bare_model(self, mock_anthropic_cls: MagicMock) -> None:
        mock_client = MagicMock()
        mock_anthropic_cls.return_value = mock_client
        mock_response = MagicMock()
        mock_response.content = []
        mock_response.usage = None
        mock_client.messages.create.return_value = mock_response

        self.provider.complete(
            task=LLMTask.TEACHER_SUMMARY,
            messages=[{"role": "user", "content": "hi"}],
            model="claude-sonnet-4-6",
        )

        _, kwargs = mock_client.messages.create.call_args
        assert kwargs["model"] == "claude-sonnet-4-6"

    @patch("anthropic.Anthropic")
    def test_multiple_anthropic_slugs_stripped(
        self, mock_anthropic_cls: MagicMock
    ) -> None:
        slugs = [
            "anthropic/claude-3-opus-20240229",
            "anthropic/claude-3-sonnet-20240229",
            "anthropic/claude-3-haiku-20240307",
            "anthropic/claude-sonnet-4-6",
        ]
        mock_client = MagicMock()
        mock_anthropic_cls.return_value = mock_client
        mock_response = MagicMock()
        mock_response.content = []
        mock_response.usage = None
        mock_client.messages.create.return_value = mock_response

        for slug in slugs:
            self.provider.complete(
                task=LLMTask.TEACHER_SUMMARY,
                messages=[{"role": "user", "content": "hi"}],
                model=slug,
            )

            _, kwargs = mock_client.messages.create.call_args
            assert kwargs["model"] == slug.split("anthropic/", 1)[1]
