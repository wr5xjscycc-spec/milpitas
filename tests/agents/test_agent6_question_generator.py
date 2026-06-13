"""Tests for Agent 6 — QuestionGeneratorAgent."""
import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from echomind.agents.agent6_question_generator import QuestionGeneratorAgent, CONCEPT_META
from echomind.schemas.models import GeneratedQuestion, QuestionBatch
from echomind.llm.router import LLMResponse

pytestmark = pytest.mark.asyncio


def make_valid_batch(concept_id="counting_1_5") -> QuestionBatch:
    """Create a valid 5-question batch for testing."""
    return QuestionBatch(
        concept_id=concept_id,
        questions=[
            GeneratedQuestion(
                type="multiple_choice",
                prompt=f"Q{i}?",
                options=["A", "B", "C", "D"],
                correct_index=0,
                correct_order=None,
                explanation="Because A.",
            )
            for i in range(5)
        ],
    )


@pytest.fixture
def mock_redis():
    redis = AsyncMock()
    redis.get = AsyncMock(return_value=None)
    redis.set = AsyncMock()
    return redis


@pytest.fixture
def mock_llm_router():
    router = MagicMock()
    return router


@pytest.fixture
def agent(mock_llm_router, mock_redis):
    return QuestionGeneratorAgent(mock_llm_router, mock_redis)


class TestCacheHit:
    async def test_returns_cached_batch_without_llm_call(self, agent, mock_redis, mock_llm_router):
        batch = make_valid_batch()
        mock_redis.get = AsyncMock(return_value=batch.model_dump_json().encode())

        result = await agent.generate("counting_1_5")

        assert result.concept_id == "counting_1_5"
        assert len(result.questions) == 5
        mock_llm_router.complete.assert_not_called()


class TestLLMSuccess:
    async def test_returns_valid_batch_from_llm(self, agent, mock_llm_router, mock_redis):
        batch = make_valid_batch()
        mock_llm_router.complete.return_value = LLMResponse(
            text=batch.model_dump_json(),
            parsed=batch,
            provider="mock",
            model="mock",
        )

        result = await agent.generate("counting_1_5")

        assert len(result.questions) == 5
        assert all(q.type == "multiple_choice" for q in result.questions)

    async def test_caches_result_after_generation(self, agent, mock_llm_router, mock_redis):
        batch = make_valid_batch()
        mock_llm_router.complete.return_value = LLMResponse(
            text=batch.model_dump_json(),
            parsed=batch,
            provider="mock",
            model="mock",
        )

        await agent.generate("counting_1_5")

        mock_redis.set.assert_called_once()
        call_args = mock_redis.set.call_args
        assert "qgen:counting_1_5" in call_args[0][0]


class TestFallback:
    async def test_returns_fallback_on_llm_failure(self, agent, mock_llm_router, mock_redis):
        mock_llm_router.complete.side_effect = Exception("LLM error")

        result = await agent.generate("counting_1_5")

        assert len(result.questions) == 5
        assert result.concept_id == "counting_1_5"
        assert all(q.type == "multiple_choice" for q in result.questions)

    async def test_fallback_for_unknown_concept(self, agent, mock_llm_router, mock_redis):
        mock_llm_router.complete.side_effect = Exception("LLM error")

        result = await agent.generate("unknown_concept_xyz")

        assert len(result.questions) == 5


class TestValidation:
    def test_validate_question_rejects_wrong_option_count(self, agent):
        q = GeneratedQuestion(
            type="multiple_choice",
            prompt="Q?",
            options=["A", "B"],
            correct_index=0,
            explanation="Because.",
        )

        with pytest.raises(ValueError, match="4 options"):
            agent._validate_question(q)

    def test_validate_question_rejects_invalid_correct_index(self, agent):
        q = GeneratedQuestion(
            type="multiple_choice",
            prompt="Q?",
            options=["A", "B", "C", "D"],
            correct_index=10,
            explanation="Because.",
        )

        with pytest.raises(ValueError, match="out of range"):
            agent._validate_question(q)

    def test_validate_order_sequence_requires_correct_order(self, agent):
        q = GeneratedQuestion(
            type="order_sequence",
            prompt="Q?",
            options=["A", "B", "C"],
            correct_index=None,
            correct_order=None,
            explanation="E.",
        )

        with pytest.raises(ValueError, match="correct_order"):
            agent._validate_question(q)

    def test_validate_order_sequence_must_be_permutation(self, agent):
        q = GeneratedQuestion(
            type="order_sequence",
            prompt="Q?",
            options=["A", "B", "C"],
            correct_index=None,
            correct_order=[0, 0, 0],
            explanation="E.",
        )

        with pytest.raises(ValueError, match="permutation"):
            agent._validate_question(q)

    def test_validate_true_false_requires_true_false_options(self, agent):
        q = GeneratedQuestion(
            type="true_false",
            prompt="Q?",
            options=["Yes", "No"],
            correct_index=0,
            explanation="E.",
        )

        with pytest.raises(ValueError):
            agent._validate_question(q)


class TestConceptMeta:
    def test_all_18_concepts_have_meta(self):
        expected = {
            "counting_1_5",
            "counting_6_10",
            "shape_recognition",
            "size_comparison",
            "pattern_recognition_ab",
            "pattern_recognition_abc",
            "phoneme_awareness_initial_sounds",
            "rhyme_recognition",
            "vocabulary_animal_names",
            "vocabulary_color_names",
            "vocabulary_action_words",
            "letter_recognition_abcde",
            "cause_effect_physical",
            "cause_effect_social",
            "persistence_try_again",
            "curiosity_following",
            "turn_taking_awareness",
            "sequence_understanding_first_then_last",
        }

        assert set(CONCEPT_META.keys()) == expected

    def test_each_meta_has_domain_and_goal(self):
        for cid, meta in CONCEPT_META.items():
            assert "domain" in meta, f"{cid} missing domain"
            assert "goal" in meta, f"{cid} missing goal"
            assert meta["domain"] in {"Mathematics", "Language & Literacy", "Approaches to Learning"}


class TestPromptBuilding:
    def test_prompt_includes_concept_id_and_domain(self, agent):
        prompt = agent._build_prompt("counting_1_5", "not_started", [], 5)

        assert "counting_1_5" in prompt
        assert "Mathematics" in prompt

    def test_prompt_includes_prior_wrong_answers(self, agent):
        prompt = agent._build_prompt("counting_1_5", "not_started", ["Which is 3?"], 5)

        assert "Which is 3?" in prompt

    def test_prompt_clamps_age(self, agent):
        prompt = agent._build_prompt("counting_1_5", "not_started", [], 10)

        assert "6" in prompt
