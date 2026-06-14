from __future__ import annotations

import json
import re
from typing import Any

from echomind.llm.router import LLMTask
from echomind.schemas.models import GeneratedQuestion, QuestionBatch


CLAUDE_MODEL = "claude-haiku-4-5-20251001"
CACHE_TTL_S = 3600
QUESTION_TYPES = {"multiple_choice", "fill_blank", "true_false", "order_sequence"}

CONCEPT_META: dict[str, dict[str, str]] = {
    # Math — Common Core 4th-5th grade
    "fractions_equivalence": {
        "domain": "Math",
        "standard": "4.NF.A.1-2",
        "goal": "Recognize and generate equivalent fractions, compare fractions with unlike denominators using benchmarks and common denominators.",
    },
    "decimal_place_value": {
        "domain": "Math",
        "standard": "5.NBT.A.1-4",
        "goal": "Understand decimal place value to thousandths, compare decimals, and round to any place using place-value understanding.",
    },
    "multi_digit_operations": {
        "domain": "Math",
        "standard": "4.NBT.B.5-6",
        "goal": "Multiply multi-digit whole numbers and find whole-number quotients and remainders using strategies based on place value.",
    },
    "geometry_2d_shapes": {
        "domain": "Math",
        "standard": "4.G.A.1-3",
        "goal": "Draw and identify points, lines, line segments, rays, and angles; classify shapes by properties including line symmetry.",
    },
    "data_and_measurement": {
        "domain": "Math",
        "standard": "4.MD.B.4 / 5.MD.B.2",
        "goal": "Make and interpret line plots to display a data set of measurements in fractions; solve problems using information in line plots.",
    },
    "expressions_and_patterns": {
        "domain": "Math",
        "standard": "5.OA.A.1-2 / 5.OA.B.3",
        "goal": "Write and interpret numerical expressions using parentheses; generate and analyze two numerical patterns and identify relationships.",
    },
    # ELA — Common Core 4th-5th grade
    "main_idea_and_details": {
        "domain": "ELA",
        "standard": "RI.4.2 / RI.5.2",
        "goal": "Determine the main idea of a text and explain how it is supported by key details; summarize the text.",
    },
    "text_evidence": {
        "domain": "ELA",
        "standard": "RI.4.1 / RI.5.1",
        "goal": "Quote accurately from a text when explaining what it says explicitly and when drawing inferences.",
    },
    "vocabulary_context_clues": {
        "domain": "ELA",
        "standard": "L.4.4 / L.5.4",
        "goal": "Use context clues, Greek and Latin affixes, and reference materials to determine or clarify the meaning of unknown words.",
    },
    "figurative_language": {
        "domain": "ELA",
        "standard": "RL.4.4 / RL.5.4 / L.4.5",
        "goal": "Interpret figurative language including similes, metaphors, idioms, and adages; explain the meaning in context.",
    },
    "text_structure": {
        "domain": "ELA",
        "standard": "RI.4.5 / RI.5.5",
        "goal": "Compare-and-contrast, cause-and-effect, and problem-solution text structures; describe how structure contributes to meaning.",
    },
    "opinion_writing": {
        "domain": "ELA",
        "standard": "W.4.1 / W.5.1",
        "goal": "Write opinion pieces that introduce a topic, state an opinion, support it with reasons and evidence, and provide a concluding statement.",
    },
    # Science — NGSS 4th-5th grade
    "matter_and_properties": {
        "domain": "Science",
        "standard": "5-PS1-1 / 5-PS1-3",
        "goal": "Develop a model to describe that matter is made of particles too small to be seen; measure and graph quantities to provide evidence for conservation of matter.",
    },
    "force_and_motion": {
        "domain": "Science",
        "standard": "3-PS2-1 / 4-PS3-1",
        "goal": "Plan and conduct investigations to provide evidence that the change in an object's motion depends on the sum of forces and the mass of the object.",
    },
    "ecosystems_food_webs": {
        "domain": "Science",
        "standard": "5-LS2-1",
        "goal": "Develop a model to describe the movement of matter among plants, animals, decomposers, and the environment in a food web.",
    },
    "earth_systems": {
        "domain": "Science",
        "standard": "5-ESS2-1 / 5-ESS2-2",
        "goal": "Describe interactions between the geosphere, biosphere, hydrosphere, and atmosphere; explain how humans affect Earth's resources.",
    },
    "energy_transfer": {
        "domain": "Science",
        "standard": "4-PS3-2 / 5-PS3-1",
        "goal": "Make observations to provide evidence that energy can be transferred from place to place by sound, light, heat, and electric currents.",
    },
    "life_cycles_and_traits": {
        "domain": "Science",
        "standard": "4-LS1-1 / 3-LS3-1",
        "goal": "Construct an argument that plants and animals have internal and external structures that support survival; distinguish inherited traits from environmentally influenced traits.",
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
        return self.llm_router.complete(
            task=LLMTask.QUESTION_GENERATION,
            messages=messages,
            response_model=QuestionBatch,
        )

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
                "standard": "",
                "goal": "Practice this academic skill with rigorous, grade-appropriate questions.",
            },
        )
        age = min(max(child_age, 9), 11)
        prior_block = "\n".join(
            f"- {answer}" for answer in prior_wrong_answers[:10]
        ) or "- None"
        return (
            "Generate exactly 5 rigorous, text-based questions for a 4th-5th grade student.\n\n"
            f"Concept ID: {concept_id}\n"
            f"Domain: {meta['domain']}\n"
            f"Standard: {meta.get('standard', '')}\n"
            f"Learning goal: {meta['goal']}\n"
            f"Mastery level: {mastery_level}\n"
            f"Child age: {age}\n\n"
            "Use grade-appropriate vocabulary, precise academic language, and clear answer choices. "
            "Avoid repeating any prior wrong-answer prompts listed below.\n\n"
            "Prior wrong answers to avoid:\n"
            f"{prior_block}\n\n"
            f"Return a JSON object with \"concept_id\": \"{concept_id}\" and a \"questions\" array of exactly 5 question objects.\n\n"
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
                "standard": "",
                "goal": "Practice this academic skill with rigorous, grade-appropriate questions.",
            },
        )
        domain = meta["domain"]
        goal = meta["goal"].rstrip(".")
        return QuestionBatch(
            concept_id=concept_id,
            questions=[
                GeneratedQuestion(
                    type="multiple_choice",
                    prompt="Which statement best describes the learning goal for this concept?",
                    options=[
                        goal,
                        "An unrelated concept",
                        "A common misconception",
                        "An incorrect procedure",
                    ],
                    correct_index=0,
                    correct_order=None,
                    explanation=f"The correct answer accurately describes the learning goal: {goal.lower()}.",
                ),
                GeneratedQuestion(
                    type="multiple_choice",
                    prompt=f"Which choice best reflects the academic focus of {domain}?",
                    options=[
                        goal,
                        "An unrelated concept",
                        "A common misconception",
                        "An incorrect procedure",
                    ],
                    correct_index=0,
                    correct_order=None,
                    explanation=f"Mastery means being able to: {goal.lower()}.",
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
                    prompt=f"Which answer connects to {concept_id}?",
                    options=[
                        goal,
                        "An unrelated concept",
                        "A common misconception",
                        "An incorrect procedure",
                    ],
                    correct_index=0,
                    correct_order=None,
                    explanation=f"That answer connects to {concept_id}.",
                ),
                GeneratedQuestion(
                    type="multiple_choice",
                    prompt="Which option is the best match for the concept goal?",
                    options=[
                        goal,
                        "An unrelated concept",
                        "A common misconception",
                        "An incorrect procedure",
                    ],
                    correct_index=0,
                    correct_order=None,
                    explanation=f"The best match is the stated learning goal: {goal.lower()}.",
                ),
            ],
        )

    def _cache_key(self, concept_id: str, mastery_level: str) -> str:
        return f"qgen:{concept_id}:{mastery_level}"

    def _strip_json_fence(self, text: str) -> str:
        cleaned = text.strip()
        return re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE).strip()
