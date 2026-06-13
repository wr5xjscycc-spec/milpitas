from __future__ import annotations

from enum import Enum
from typing import Any

import httpx
from pydantic import BaseModel


class LLMTask(str, Enum):
    INTERVENTION_DISAMBIGUATION = "intervention_disambiguation"
    CONCEPT_SEQUENCING = "concept_sequencing"
    TEACHER_SUMMARY = "teacher_summary"
    PARENT_UPDATE = "parent_update"
    QUESTION_GENERATION = "question_generation"


class LLMResponse(BaseModel):
    text: str
    parsed: BaseModel | None = None
    provider: str
    model: str
    usage: dict[str, Any] = {}


class LLMRouter:
    def __init__(self, settings: Any | None = None):
        from echomind.config import Settings

        self.settings = settings if settings is not None else Settings()
        self._provider_cache: dict[str, Any] = {}

    def complete(
        self,
        task: LLMTask,
        messages: list[dict],
        response_model: type[BaseModel] | None = None,
        tools: list | None = None,
    ) -> LLMResponse:
        provider_name, model_slug = self._resolve_route(task)
        provider = self._get_provider(provider_name)
        try:
            return provider.complete(
                task=task,
                messages=messages,
                model=model_slug,
                response_model=response_model,
                tools=tools,
            )
        except httpx.ConnectError:
            if provider_name != "selftrained":
                raise
            fallback = self._get_provider("openrouter")
            return fallback.complete(
                task=task,
                messages=messages,
                model=model_slug,
                response_model=response_model,
                tools=tools,
            )

    def _resolve_route(self, task: LLMTask) -> tuple[str, str]:
        settings = self.settings

        if settings.llm_provider == "mock":
            return "mock", "mock-model"

        route_map: dict[LLMTask, str] = {
            LLMTask.TEACHER_SUMMARY: settings.llm_route_teacher_summary,
            LLMTask.PARENT_UPDATE: settings.llm_route_parent_update,
            LLMTask.CONCEPT_SEQUENCING: settings.llm_route_concept_sequencing,
            LLMTask.INTERVENTION_DISAMBIGUATION: (
                settings.llm_route_intervention_disambiguation
            ),
            LLMTask.QUESTION_GENERATION: settings.llm_route_question_generation,
        }
        model_slug = route_map[task]

        if settings.llm_provider == "selftrained":
            return "selftrained", model_slug
        if model_slug.startswith("anthropic/"):
            return "anthropic", model_slug
        return "openrouter", model_slug

    def _get_provider(self, name: str) -> Any:
        if name in self._provider_cache:
            return self._provider_cache[name]

        from echomind.llm.providers import (
            AnthropicProvider,
            MockProvider,
            OpenRouterProvider,
            SelftrainedProvider,
        )

        settings = self.settings
        providers: dict[str, Any] = {
            "openrouter": OpenRouterProvider(api_key=settings.openrouter_api_key),
            "anthropic": AnthropicProvider(api_key=settings.anthropic_api_key),
            "mock": MockProvider(),
        }
        providers["selftrained"] = SelftrainedProvider(
            base_url=settings.llm_selftrained_base_url,
            model=settings.llm_selftrained_model,
        )
        provider = providers.get(name)
        if provider is None:
            raise ValueError(f"Unknown LLM provider: {name}")
        self._provider_cache[name] = provider
        return provider
