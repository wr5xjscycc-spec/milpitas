from __future__ import annotations

import json
import re
from typing import Any

from echomind.llm import LLMTask
from echomind.schemas.models import GeneratedQuestion, QuestionBatch


CLAUDE_MODEL = "claude-haiku-4-5-20251001"
CACHE_TTL_S = 3600
QUESTION_TYPES = {"multiple_choice", "fill_blank", "true_false", "order_sequence"}

CONCEPT_META: dict[str, dict[str, str]] = {
    "counting_1_5": {
        "domain": "Mathematics",
        "goal": "Count up to 5 objects using one-to-one correspondence, count from 1 to 5, and identify numerals 1 through 5.",
    },
    "counting_6_10": {
        "domain": "Mathematics",
        "goal": "Count up to 10 objects using one-to-one correspondence, count from 6 to 10, and identify numerals 6 through 10.",
    },
    "shape_recognition": {
        "domain": "Mathematics",
        "goal": "Identify and name circles, squares, and triangles, and tell how these shapes are different.",
    },
    "size_comparison": {
        "domain": "Mathematics",
        "goal": "Compare objects and groups by size and amount, including big/small and more/less.",
    },
    "pattern_recognition_ab": {
        "domain": "Mathematics",
        "goal": "Recognize, copy, and extend a simple ABAB pattern.",
    },
    "pattern_recognition_abc": {
        "domain": "Mathematics",
        "goal": "Recognize, copy, and extend a simple ABCABC pattern.",
    },
    "phoneme_awareness_initial_sounds": {
        "domain": "Language & Literacy",
        "goal": "Identify beginning sounds in familiar words and match words that start with the same sound.",
    },
    "rhyme_recognition": {
        "domain": "Language & Literacy",
        "goal": "Recognize rhyming words and produce a word that rhymes with a given word.",
    },
    "vocabulary_animal_names": {
        "domain": "Language & Literacy",
        "goal": "Identify common animals by name and point to a named animal when asked.",
    },
    "vocabulary_color_names": {
        "domain": "Language & Literacy",
        "goal": "Identify common colors by name and point to a named color when asked.",
    },
    "vocabulary_action_words": {
        "domain": "Language & Literacy",
        "goal": "Identify action words such as run, jump, eat, and sleep, and match actions to words.",
    },
    "letter_recognition_abcde": {
        "domain": "Language & Literacy",
        "goal": "Identify uppercase letters A through E and match uppercase letters to lowercase letters.",
    },
    "cause_effect_physical": {
        "domain": "Approaches to Learning",
        "goal": "Explore what happens when an object is manipulated and repeat actions to produce a known effect.",
    },
    "cause_effect_social": {
        "domain": "Approaches to Learning",
        "goal": "Notice that actions affect other people's reactions and use social actions to get a response.",
    },
    "persistence_try_again": {
        "domain": "Approaches to Learning",
        "goal": "Try a task again after an initial failure and ask for help or try a different approach when stuck.",
    },
    "curiosity_following": {
        "domain": "Approaches to Learning",
        "goal": "Show interest in new objects or activities and explore materials independently.",
    },
    "turn_taking_awareness": {
        "domain": "Approaches to Learning",
        "goal": "Wait for a turn in a game or activity and recognize when it is someone else's turn.",
    },
    "sequence_understanding_first_then_last": {
        "domain": "Approaches to Learning",
        "goal": "Understand and follow a two-step sequence and identify what comes first and what comes last.",
    },
}


class QuestionGeneratorAgent:
    def __init__(self, llm_router: Any, redis: Any) -> None:
        self.llm_router = llm_router
        self.redis = redis

    async def generate(
        self,
        concept_id: str,
        mastery_level: str = "not_started",
        prior_wrong_answers: list[str] | None = None,
        child_age: int = 5,
    ) -> QuestionBatch:
        prior_wrong_answers = prior_wrong_answers or []
        cache_key = self._cache_key(concept_id, mastery_level)
        cached = await self.redis.get(cache_key)
        if cached is not None:
            if isinstance(cached, bytes):
                cached = cached.decode()
            return QuestionBatch.model_validate_json(cached)

        last_error: Exception | None = None
        for _ in range(2):
            try:
                batch = await self._generate_once(
                    concept_id=concept_id,
                    mastery_level=mastery_level,
                    prior_wrong_answers=prior_wrong_answers,
                    child_age=child_age,
                )
                await self.redis.set(
                    cache_key,
                    batch.model_dump_json(),
                    ex=CACHE_TTL_S,
                )
                return batch
            except Exception as exc:
                last_error = exc

        return self._fallback_batch(concept_id, last_error)

    async def _generate_once(
        self,
        concept_id: str,
        mastery_level: str,
        prior_wrong_answers: list[str],
        child_age: int,
    ) -> QuestionBatch:
        messages = [
            {
                "role": "user",
                "content": self._build_prompt(
                    concept_id=concept_id,
                    mastery_level=mastery_level,
                    prior_wrong_answers=prior_wrong_answers,
                    child_age=child_age,
                ),
            }
        ]
        response = self._call_llm(messages)
        parsed = response.parsed if response.parsed is not None else None
        if parsed is not None:
            return self._validate_batch(parsed)

        return self._parse_response(response.text or "", concept_id)

    def _call_llm(self, messages: list[dict[str, str]]) -> Any:
        settings = getattr(self.llm_router, "settings", None)
        original_route = None
        had_route = settings is not None and hasattr(settings, "llm_route_teacher_summary")
        if had_route:
            original_route = getattr(settings, "llm_route_teacher_summary")
            setattr(settings, "llm_route_teacher_summary", f"anthropic/{CLAUDE_MODEL}")

        try:
            return self.llm_router.complete(
                task=LLMTask.TEACHER_SUMMARY,
                messages=messages,
                response_model=QuestionBatch,
            )
        finally:
            if had_route:
                setattr(settings, "llm_route_teacher_summary", original_route)

    def _build_prompt(
        self,
        concept_id: str,
        mastery_level: str,
        prior_wrong_answers: list[str],
        child_age: int,
    ) -> str:
        meta = CONCEPT_META.get(
            concept_id,
            {
                "domain": "Learning",
                "goal": "Practice this early learning skill with simple, encouraging questions.",
            },
        )
        age = min(max(child_age, 3), 6)
        prior_block = "\n".join(
            f"- {answer}" for answer in prior_wrong_answers[:10]
        ) or "- None"
        return (
            "Generate exactly 5 short, text-and-emoji questions for an early learner.\n\n"
            f"Concept ID: {concept_id}\n"
            f"ELOF domain: {meta['domain']}\n"
            f"Learning goal: {meta['goal']}\n"
            f"Mastery level: {mastery_level}\n"
            f"Child age: {age}\n\n"
            "Use simple words, short prompts, friendly encouragement, and no images. "
            "Avoid repeating any prior wrong-answer prompts listed below.\n\n"
            "Prior wrong answers to avoid:\n"
            f"{prior_block}\n\n"
            "Return only a JSON array of exactly 5 question objects. Do not use markdown.\n\n"
            "Question type schemas:\n"
            "1. multiple_choice: {\"type\":\"multiple_choice\",\"prompt\":\"string\",\"options\":[4 strings],\"correct_index\":0,\"correct_order\":null,\"explanation\":\"string\"}\n"
            "2. fill_blank: {\"type\":\"fill_blank\",\"prompt\":\"string with one blank\",\"options\":[4 word/phrase chips],\"correct_index\":0,\"correct_order\":null,\"explanation\":\"string\"}\n"
            "3. true_false: {\"type\":\"true_false\",\"prompt\":\"string\",\"options\":[\"True\",\"False\"],\"correct_index\":0,\"correct_order\":null,\"explanation\":\"string\"}\n"
            "4. order_sequence: {\"type\":\"order_sequence\",\"prompt\":\"string\",\"options\":[3 or 4 shuffled items],\"correct_index\":null,\"correct_order\":[0,2,1,3],\"explanation\":\"string\"}\n\n"
            "Rules: correct_index is required for multiple_choice, fill_blank, and true_false. "
            "correct_order is required only for order_sequence and must be a permutation of the option indexes. "
            "Keep every explanation to one gentle sentence Echo can say after a wrong answer."
        )

    def _parse_response(self, text: str, concept_id: str) -> QuestionBatch:
        cleaned = self._strip_json_fence(text)
        payload = json.loads(cleaned)
        if isinstance(payload, list):
            payload = {"concept_id": concept_id, "questions": payload}
        if not isinstance(payload, dict):
            raise ValueError("Question response must be a JSON object or array")
        return self._validate_batch(QuestionBatch.model_validate(payload))

    def _validate_batch(self, batch: Any) -> QuestionBatch:
        if not isinstance(batch, QuestionBatch):
            raise ValueError("LLM response did not parse as QuestionBatch")
        if len(batch.questions) != 5:
            raise ValueError("QuestionBatch must contain exactly 5 questions")
        for question in batch.questions:
            self._validate_question(question)
        return batch

    def _validate_question(self, question: GeneratedQuestion) -> None:
        if question.type not in QUESTION_TYPES:
            raise ValueError(f"Invalid question type: {question.type}")
        if question.type in {"multiple_choice", "fill_blank"} and len(question.options) != 4:
            raise ValueError(f"{question.type} requires exactly 4 options")
        if question.type == "true_false" and question.options != ["True", "False"]:
            raise ValueError("true_false requires options ['True', 'False']")
        if question.type == "order_sequence" and not 3 <= len(question.options) <= 4:
            raise ValueError("order_sequence requires 3 or 4 options")
        if question.type == "order_sequence":
            if question.correct_order is None:
                raise ValueError("order_sequence requires correct_order")
            if sorted(question.correct_order) != list(range(len(question.options))):
                raise ValueError("correct_order must be a permutation of option indexes")
            return
        if question.correct_index is None:
            raise ValueError(f"{question.type} requires correct_index")
        if not 0 <= question.correct_index < len(question.options):
            raise ValueError("correct_index is out of range")

    def _fallback_batch(self, concept_id: str, last_error: Exception | None = None) -> QuestionBatch:
        meta = CONCEPT_META.get(
            concept_id,
            {
                "domain": "Learning",
                "goal": "Practice this early learning skill with simple, encouraging questions.",
            },
        )
        domain = meta["domain"]
        goal = meta["goal"].rstrip(".")
        return QuestionBatch(
            concept_id=concept_id,
            questions=[
                GeneratedQuestion(
                    type="multiple_choice",
                    prompt=f"What is this lesson about?",
                    options=[
                        goal,
                        "Taking a nap",
                        "Building a tower only",
                        "Running fast",
                    ],
                    correct_index=0,
                    correct_order=None,
                    explanation=f"This lesson is about {goal.lower()}.",
                ),
                GeneratedQuestion(
                    type="multiple_choice",
                    prompt=f"Which idea matches the {domain.lower()} goal?",
                    options=[
                        goal,
                        "A different lesson",
                        "A random color",
                        "A loud noise",
                    ],
                    correct_index=0,
                    correct_order=None,
                    explanation=f"That choice matches the {domain.lower()} learning goal.",
                ),
                GeneratedQuestion(
                    type="multiple_choice",
                    prompt="What should you do if the first try is tricky?",
                    options=[
                        "Try again and ask for help",
                        "Stop forever",
                        "Guess without looking",
                        "Close your eyes",
                    ],
                    correct_index=0,
                    correct_order=None,
                    explanation="Trying again helps your brain learn.",
                ),
                GeneratedQuestion(
                    type="multiple_choice",
                    prompt="Which choice sounds most helpful for learning?",
                    options=[
                        "Look carefully and think",
                        "Rush and ignore the question",
                        "Pick anything randomly",
                        "Give up right away",
                    ],
                    correct_index=0,
                    correct_order=None,
                    explanation="Looking carefully helps you choose the best answer.",
                ),
                GeneratedQuestion(
                    type="multiple_choice",
                    prompt=f"Which answer connects to {concept_id}?",
                    options=[
                        goal,
                        "Something unrelated",
                        "A made-up rule",
                        "A different subject",
                    ],
                    correct_index=0,
                    correct_order=None,
                    explanation=f"That answer connects to {concept_id}.",
                ),
            ],
        )

    def _cache_key(self, concept_id: str, mastery_level: str) -> str:
        return f"qgen:{concept_id}:{mastery_level}"

    def _strip_json_fence(self, text: str) -> str:
        cleaned = text.strip()
        return re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE).strip()
