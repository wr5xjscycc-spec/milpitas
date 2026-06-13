from __future__ import annotations

from datetime import datetime

import pytest

from echomind.config import Settings
from echomind.llm import LLMResponse, LLMRouter, LLMTask
from echomind.llm.providers import MockProvider
from echomind.schemas import ParentUpdate, TeacherSummary

MOCK_SETTINGS = Settings(llm_provider="mock")


class TestLLMTask:
    def test_enum_values(self) -> None:
        assert (
            LLMTask.INTERVENTION_DISAMBIGUATION.value == "intervention_disambiguation"
        )
        assert LLMTask.CONCEPT_SEQUENCING.value == "concept_sequencing"
        assert LLMTask.TEACHER_SUMMARY.value == "teacher_summary"
        assert LLMTask.PARENT_UPDATE.value == "parent_update"

    def test_enum_members(self) -> None:
        assert len(LLMTask) == 5
        assert LLMTask.QUESTION_GENERATION.value == "question_generation"


class TestMockProvider:
    def setup_method(self) -> None:
        self.router = LLMRouter(settings=MOCK_SETTINGS)

    def test_complete_intervention_disambiguation(self) -> None:
        resp = self.router.complete(
            task=LLMTask.INTERVENTION_DISAMBIGUATION,
            messages=[{"role": "user", "content": "What should we do?"}],
        )
        assert isinstance(resp, LLMResponse)
        assert "rhythm_led" in resp.text
        assert resp.provider == "mock"
        assert resp.model == "mock-model"
        assert resp.parsed is None
        assert isinstance(resp.usage, dict)

    def test_complete_concept_sequencing(self) -> None:
        resp = self.router.complete(
            task=LLMTask.CONCEPT_SEQUENCING,
            messages=[{"role": "user", "content": "What next?"}],
        )
        assert "counting_1_to_10" in resp.text
        assert resp.provider == "mock"

    def test_complete_teacher_summary(self) -> None:
        resp = self.router.complete(
            task=LLMTask.TEACHER_SUMMARY,
            messages=[{"role": "user", "content": "Summarize"}],
        )
        assert "one-to-one correspondence" in resp.text
        assert resp.provider == "mock"

    def test_complete_parent_update(self) -> None:
        resp = self.router.complete(
            task=LLMTask.PARENT_UPDATE,
            messages=[{"role": "user", "content": "Update parent"}],
        )
        assert "counting" in resp.text
        assert resp.provider == "mock"

    def test_complete_empty_messages(self) -> None:
        resp = self.router.complete(
            task=LLMTask.TEACHER_SUMMARY,
            messages=[],
        )
        assert isinstance(resp, LLMResponse)
        assert resp.provider == "mock"

    def test_structured_output_teacher_summary(self) -> None:
        resp = self.router.complete(
            task=LLMTask.TEACHER_SUMMARY,
            messages=[{"role": "user", "content": "Summarize"}],
            response_model=TeacherSummary,
        )
        assert resp.parsed is not None
        assert isinstance(resp.parsed, TeacherSummary)
        assert resp.parsed.session_id == "mock-session"
        assert resp.parsed.child_id == "mock-child"
        assert isinstance(resp.parsed.generated_at, datetime)

    def test_structured_output_parent_update(self) -> None:
        resp = self.router.complete(
            task=LLMTask.PARENT_UPDATE,
            messages=[{"role": "user", "content": "Update parent"}],
            response_model=ParentUpdate,
        )
        assert resp.parsed is not None
        assert isinstance(resp.parsed, ParentUpdate)
        assert resp.parsed.session_id == "mock-session"
        assert resp.parsed.text == MockProvider.CANNED_TEXTS[LLMTask.PARENT_UPDATE]
        assert resp.parsed.generated_at is not None

    def test_structured_output_no_response_model(self) -> None:
        resp = self.router.complete(
            task=LLMTask.TEACHER_SUMMARY,
            messages=[{"role": "user", "content": "Summarize"}],
        )
        assert resp.parsed is None

    def test_usage_returns_empty_dict(self) -> None:
        resp = self.router.complete(
            task=LLMTask.CONCEPT_SEQUENCING,
            messages=[{"role": "user", "content": "hi"}],
        )
        assert resp.usage == {
            "total_tokens": 0,
            "prompt_tokens": 0,
            "completion_tokens": 0,
        }

    def test_all_tasks_return_promptly(self) -> None:
        for task in LLMTask:
            resp = self.router.complete(
                task=task,
                messages=[{"role": "user", "content": "test"}],
            )
            assert isinstance(resp, LLMResponse)
            assert resp.provider == "mock"


@pytest.mark.integration
class TestOpenRouterProvider:
    def test_no_key_raises(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
        settings = Settings(llm_provider="openrouter", openrouter_api_key="")
        router = LLMRouter(settings=settings)
        with pytest.raises(ValueError, match="API key not configured"):
            router.complete(
                task=LLMTask.TEACHER_SUMMARY,
                messages=[{"role": "user", "content": "hi"}],
            )


@pytest.mark.integration
class TestAnthropicProvider:
    def test_no_key_raises(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        settings = Settings(
            llm_provider="openrouter",
            openrouter_api_key="",
            anthropic_api_key="",
            llm_route_teacher_summary="anthropic/claude-sonnet-4-6",
        )
        router = LLMRouter(settings=settings)
        with pytest.raises(ValueError, match="API key not configured"):
            router.complete(
                task=LLMTask.TEACHER_SUMMARY,
                messages=[{"role": "user", "content": "hi"}],
            )


class TestProviderSelection:
    def test_mock_provider_from_settings(self) -> None:
        settings = Settings(llm_provider="mock")
        router = LLMRouter(settings=settings)
        resp = router.complete(
            task=LLMTask.TEACHER_SUMMARY,
            messages=[{"role": "user", "content": "hi"}],
        )
        assert resp.provider == "mock"

    def test_openrouter_provider_for_default_routes(self) -> None:
        settings = Settings(
            llm_provider="openrouter",
            openrouter_api_key="sk-test-key",
        )
        router = LLMRouter(settings=settings)
        provider = router._get_provider("openrouter")
        assert provider is not None
