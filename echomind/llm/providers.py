from __future__ import annotations

import json
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel

from echomind.llm.router import LLMResponse, LLMTask


class BaseLLMProvider(ABC):
    @abstractmethod
    def complete(
        self,
        task: LLMTask,
        messages: list[dict],
        model: str,
        response_model: type[BaseModel] | None = None,
        tools: list | None = None,
    ) -> LLMResponse: ...


class MockProvider(BaseLLMProvider):
    CANNED_TEXTS: dict[LLMTask, str] = {
        LLMTask.INTERVENTION_DISAMBIGUATION: (
            "Switch to rhythm_led channel at moderate intensity."
        ),
        LLMTask.CONCEPT_SEQUENCING: "Next concept: counting_1_to_10",
        LLMTask.TEACHER_SUMMARY: (
            "The child showed strong engagement in counting activities "
            "and demonstrated understanding of one-to-one correspondence."
        ),
        LLMTask.PARENT_UPDATE: (
            "Your child explored counting today with good focus and persistence."
        ),
        LLMTask.QUESTION_GENERATION: "Mock question batch generated.",
    }

    def complete(
        self,
        task: LLMTask,
        messages: list[dict],
        model: str,
        response_model: type[BaseModel] | None = None,
        tools: list | None = None,
    ) -> LLMResponse:
        text = self.CANNED_TEXTS.get(task, "Mock response.")
        parsed: BaseModel | None = None
        if response_model is not None:
            parsed = self._canned_instance(response_model, task)
        return LLMResponse(
            text=text,
            parsed=parsed,
            provider="mock",
            model=model,
            usage={"total_tokens": 0, "prompt_tokens": 0, "completion_tokens": 0},
        )

    def _canned_instance(
        self, model_class: type[BaseModel], task: LLMTask
    ) -> BaseModel:
        now = datetime.now(timezone.utc)
        name = model_class.__name__

        if name == "TeacherSummary":
            return model_class(
                session_id="mock-session",
                child_id="mock-child",
                text=self.CANNED_TEXTS[task],
                generated_at=now,
            )
        if name == "ParentUpdate":
            return model_class(
                session_id="mock-session",
                child_id="mock-child",
                text=self.CANNED_TEXTS[task],
                generated_at=now,
            )
        if name == "QuestionBatch":
            from echomind.schemas.models import GeneratedQuestion

            return model_class(
                concept_id="mock-concept",
                questions=[
                    GeneratedQuestion(
                        type="multiple_choice",
                        prompt=f"Question {i+1}?",
                        options=["A", "B", "C", "D"],
                        correct_index=0,
                        correct_order=None,
                        explanation="The answer is A.",
                    )
                    for i in range(5)
                ],
            )

        kwargs: dict[str, Any] = {}
        for field_name, field_info in model_class.model_fields.items():
            if field_info.is_required():
                anno = field_info.annotation
                if anno is str or (
                    hasattr(anno, "__origin__") and anno.__origin__ is str
                ):
                    kwargs[field_name] = f"mock-{field_name}"
                elif anno is int:
                    kwargs[field_name] = 0
                elif anno is float:
                    kwargs[field_name] = 0.0
                elif anno is bool:
                    kwargs[field_name] = False
                elif anno is datetime:
                    kwargs[field_name] = now
                elif hasattr(anno, "__origin__") and anno.__origin__ is list:
                    kwargs[field_name] = []
                elif hasattr(anno, "__origin__") and anno.__origin__ is dict:
                    kwargs[field_name] = {}
                else:
                    try:
                        if hasattr(anno, "__name__"):
                            kwargs[field_name] = anno(mock=True)
                        else:
                            kwargs[field_name] = anno()
                    except Exception:
                        kwargs[field_name] = f"mock-{field_name}"
            else:
                kwargs[field_name] = field_info.default
        return model_class(**kwargs)


class OpenRouterProvider(BaseLLMProvider):
    BASE_URL = "https://openrouter.ai/api/v1"

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    def complete(
        self,
        task: LLMTask,
        messages: list[dict],
        model: str,
        response_model: type[BaseModel] | None = None,
        tools: list | None = None,
    ) -> LLMResponse:
        if not self.api_key:
            raise ValueError(
                "OpenRouter API key not configured. "
                "Set OPENROUTER_API_KEY in your environment or .env file."
            )
        from openai import OpenAI

        # Bounded timeout + single retry so a slow/queued free-tier call fails fast
        # instead of wedging the worker (the OpenAI SDK default is 600s).
        client = OpenAI(
            api_key=self.api_key,
            base_url=self.BASE_URL,
            timeout=45.0,
            max_retries=1,
        )
        return self._call_openai_compatible(
            client, model, messages, response_model, tools
        )

    def _call_openai_compatible(
        self,
        client: Any,
        model: str,
        messages: list[dict],
        response_model: type[BaseModel] | None = None,
        tools: list | None = None,
    ) -> LLMResponse:
        kwargs: dict[str, Any] = {"model": model, "messages": messages}
        if tools:
            kwargs["tools"] = tools

        if response_model is not None:
            schema = response_model.model_json_schema()
            kwargs["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": response_model.__name__,
                    "schema": schema,
                },
            }

        response = client.chat.completions.create(**kwargs)
        choice = response.choices[0]
        text = choice.message.content or ""
        finish = getattr(choice, "finish_reason", None)

        parsed: BaseModel | None = None
        if response_model is not None and text:
            try:
                parsed = response_model.model_validate_json(text)
            except Exception:
                if finish == "length":
                    text += '"}'
                    try:
                        parsed = response_model.model_validate_json(text)
                    except Exception:
                        pass

        usage = {}
        if hasattr(response, "usage") and response.usage is not None:
            usage = {
                "total_tokens": response.usage.total_tokens or 0,
                "prompt_tokens": response.usage.prompt_tokens or 0,
                "completion_tokens": response.usage.completion_tokens or 0,
            }

        return LLMResponse(
            text=text,
            parsed=parsed,
            provider="openrouter",
            model=model,
            usage=usage,
        )


class AnthropicProvider(BaseLLMProvider):
    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    def complete(
        self,
        task: LLMTask,
        messages: list[dict],
        model: str,
        response_model: type[BaseModel] | None = None,
        tools: list | None = None,
    ) -> LLMResponse:
        if not self.api_key:
            raise ValueError(
                "Anthropic API key not configured. "
                "Set ANTHROPIC_API_KEY in your environment or .env file."
            )
        model = model.removeprefix("anthropic/")
        from anthropic import Anthropic

        client = Anthropic(api_key=self.api_key)
        return self._call_anthropic(client, model, messages, response_model, tools)

    def _call_anthropic(
        self,
        client: Any,
        model: str,
        messages: list[dict],
        response_model: type[BaseModel] | None = None,
        tools: list | None = None,
    ) -> LLMResponse:
        kwargs: dict[str, Any] = {
            "model": model,
            "max_tokens": 4096,
            "messages": messages,
        }

        parsed: BaseModel | None = None
        if response_model is not None:
            schema = response_model.model_json_schema()
            tool_name = "respond_structured"
            kwargs["tools"] = [
                {
                    "name": tool_name,
                    "description": f"Respond with a valid {response_model.__name__}",
                    "input_schema": schema,
                }
            ]
            kwargs["tool_choice"] = {"type": "tool", "name": tool_name}
        elif tools:
            kwargs["tools"] = tools

        response = client.messages.create(**kwargs)
        text = ""
        usage: dict[str, Any] = {}

        if hasattr(response, "usage") and response.usage is not None:
            usage = {
                "total_tokens": (response.usage.input_tokens or 0)
                + (response.usage.output_tokens or 0),
                "prompt_tokens": response.usage.input_tokens or 0,
                "completion_tokens": response.usage.output_tokens or 0,
            }

        for block in response.content:
            if block.type == "text":
                text += block.text
            elif block.type == "tool_use" and response_model is not None:
                raw = json.dumps(block.input)
                if not text:
                    text = raw
                try:
                    parsed = response_model.model_validate(block.input)
                except Exception:
                    pass

        return LLMResponse(
            text=text,
            parsed=parsed,
            provider="anthropic",
            model=model,
            usage=usage,
        )


class SelftrainedProvider(BaseLLMProvider):
    def __init__(self, base_url: str, model: str) -> None:
        import openai

        self.base_url = base_url
        self.model = model
        self._client = openai.OpenAI(base_url=base_url, api_key="ollama")

    def complete(
        self,
        task: LLMTask,
        messages: list[dict],
        model: str,
        response_model: type[BaseModel] | None = None,
        tools: list | None = None,
    ) -> LLMResponse:
        import openai

        kwargs: dict[str, Any] = {"model": model, "messages": messages}
        if tools:
            kwargs["tools"] = tools

        if response_model is not None:
            schema = response_model.model_json_schema()
            kwargs["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": response_model.__name__,
                    "schema": schema,
                },
            }

        response = self._client.chat.completions.create(**kwargs)
        choice = response.choices[0]
        text = choice.message.content or ""

        parsed: BaseModel | None = None
        if response_model is not None and text:
            try:
                parsed = response_model.model_validate_json(text)
            except Exception:
                pass

        usage = {}
        if hasattr(response, "usage") and response.usage is not None:
            usage = {
                "total_tokens": response.usage.total_tokens or 0,
                "prompt_tokens": response.usage.prompt_tokens or 0,
                "completion_tokens": response.usage.completion_tokens or 0,
            }

        return LLMResponse(
            text=text,
            parsed=parsed,
            provider="selftrained",
            model=model,
            usage=usage,
        )
