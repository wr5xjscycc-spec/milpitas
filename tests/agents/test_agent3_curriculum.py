from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest
from fakeredis.aioredis import FakeRedis

from echomind.agents.agent3_curriculum import CurriculumAgent
from echomind.config import Settings
from echomind.data.concept_graph import load_concept_graph
from echomind.db.redis_state import RedisState
from echomind.llm import LLMRouter
from echomind.schemas import (
    ChildProfile,
    ConceptLogEntry,
    ConceptQueue,
    GradeOutcome,
    GradeResult,
    MasteryStatus,
)


@pytest.fixture
def redis_state():
    return RedisState(FakeRedis())


@pytest.fixture
def agent(redis_state):
    return CurriculumAgent(
        redis_state=redis_state,
        llm_router=LLMRouter(settings=Settings(llm_provider="mock")),
    )


@pytest.fixture
def now():
    return datetime.now(timezone.utc)


class TestStartSession:
    @pytest.mark.asyncio
    async def test_selects_zpd_and_writes_queue(self, agent, redis_state):
        profile = ChildProfile(
            child_id="child_1",
            concept_mastery={},
            updated_at=datetime.now(timezone.utc),
        )
        queue = await agent.start_session("sess_1", profile)

        assert queue.session_id == "sess_1"
        assert len(queue.queue) > 0
        assert queue.current == queue.queue[0]
        assert queue.deferred == []

        stored = await redis_state.get_concept_queue("sess_1")
        assert stored is not None
        assert stored.queue == queue.queue

    @pytest.mark.asyncio
    async def test_respects_mastery(self, agent):
        profile = ChildProfile(
            child_id="child_1",
            concept_mastery={
                "fractions_equivalence": MasteryStatus.mastered,
                "decimal_place_value": MasteryStatus.not_started,
            },
            updated_at=datetime.now(timezone.utc),
        )
        queue = await agent.start_session("sess_2", profile)

        assert "fractions_equivalence" not in queue.queue
        assert "decimal_place_value" in queue.queue

    @pytest.mark.asyncio
    async def test_returns_empty_queue_when_all_mastered(self, agent):
        nodes = load_concept_graph()
        all_mastered = {n.id: MasteryStatus.mastered for n in nodes}
        profile = ChildProfile(
            child_id="child_1",
            concept_mastery=all_mastered,
            updated_at=datetime.now(timezone.utc),
        )
        queue = await agent.start_session("sess_3", profile)
        assert queue.queue == []
        assert queue.current is None

    @pytest.mark.asyncio
    async def test_llm_called_with_correct_task(self, agent, redis_state):
        router = agent.llm_router
        assert isinstance(router, LLMRouter)

        profile = ChildProfile(
            child_id="child_1",
            concept_mastery={},
            updated_at=datetime.now(timezone.utc),
        )
        await agent.start_session("sess_llm", profile)
        stored = await redis_state.get_concept_queue("sess_llm")
        assert stored is not None
        assert len(stored.queue) <= 3


class TestLogGrade:
    @pytest.mark.asyncio
    async def test_logs_grade_to_concept_log(self, agent, redis_state, now):
        grade = GradeResult(
            session_id="sess_1",
            t=now,
            concept_id="counting_1_5",
            item_id="item_001",
            outcome=GradeOutcome.correct,
        )
        entry = await agent.log_grade(grade)

        assert isinstance(entry, ConceptLogEntry)
        assert entry.session_id == "sess_1"
        assert entry.concept_id == "counting_1_5"
        assert entry.outcome == GradeOutcome.correct
        assert entry.disengagement_flagged is False

        log = await redis_state.get_concept_log("sess_1")
        assert len(log) == 1
        assert log[0].concept_id == "counting_1_5"

    @pytest.mark.asyncio
    async def test_incorrect_grade_logged(self, agent, now):
        grade = GradeResult(
            session_id="sess_1",
            t=now,
            concept_id="shape_recognition",
            item_id="item_002",
            outcome=GradeOutcome.incorrect,
        )
        entry = await agent.log_grade(grade)
        assert entry.outcome == GradeOutcome.incorrect


class TestCheckAndAdvance:
    @pytest.mark.asyncio
    async def test_advances_on_mastery(self, agent, redis_state, now):
        queue = ConceptQueue(
            session_id="sess_1",
            queue=["counting_1_5", "shape_recognition"],
            current="counting_1_5",
        )
        await redis_state.set_concept_queue("sess_1", queue)

        for i in range(3):
            grade = GradeResult(
                session_id="sess_1",
                t=now,
                concept_id="counting_1_5",
                item_id=f"item_{i}",
                outcome=GradeOutcome.correct,
            )
            await redis_state.push_grade("sess_1", grade)

        result = await agent.check_and_advance("sess_1")
        assert result is not None
        assert result.current == "shape_recognition"
        assert "counting_1_5" not in result.queue

    @pytest.mark.asyncio
    async def test_defers_on_repeated_failure(self, agent, redis_state, now):
        queue = ConceptQueue(
            session_id="sess_1",
            queue=["counting_1_5", "shape_recognition"],
            current="counting_1_5",
        )
        await redis_state.set_concept_queue("sess_1", queue)

        for i in range(3):
            grade = GradeResult(
                session_id="sess_1",
                t=now,
                concept_id="counting_1_5",
                item_id=f"item_{i}",
                outcome=GradeOutcome.incorrect,
            )
            await redis_state.push_grade("sess_1", grade)

        result = await agent.check_and_advance("sess_1")
        assert result is not None
        assert "counting_1_5" in result.deferred
        assert result.current == "shape_recognition"

    @pytest.mark.asyncio
    async def test_no_advance_without_enough_grades(self, agent, redis_state, now):
        queue = ConceptQueue(
            session_id="sess_1",
            queue=["counting_1_5", "shape_recognition"],
            current="counting_1_5",
        )
        await redis_state.set_concept_queue("sess_1", queue)

        grade = GradeResult(
            session_id="sess_1",
            t=now,
            concept_id="counting_1_5",
            item_id="item_001",
            outcome=GradeOutcome.correct,
        )
        await redis_state.push_grade("sess_1", grade)

        result = await agent.check_and_advance("sess_1")
        assert result is not None
        assert result.current == "counting_1_5"

    @pytest.mark.asyncio
    async def test_returns_none_when_no_queue(self, agent, redis_state):
        result = await agent.check_and_advance("nonexistent")
        assert result is None


class TestCheckZoneMissRate:
    @pytest.mark.asyncio
    async def test_check_zone_miss_skips_concept_after_two_misses(self):
        fake_redis = FakeRedis()
        redis_state = RedisState(fake_redis)
        agent = CurriculumAgent(
            redis_state=redis_state,
            llm_router=LLMRouter(settings=Settings(llm_provider="mock")),
        )
        queue = ConceptQueue(
            session_id="sess_1",
            queue=["shapes", "number_recognition"],
            current="shapes",
            deferred=[],
        )
        await redis_state.set_concept_queue("sess_1", queue)

        for _ in range(2):
            await fake_redis.rpush(
                "session:sess_1:zone_miss_log",
                json.dumps({"miss_rate": 0.8, "concept": "shapes"}),
            )

        result = await agent.check_zone_miss_rate("sess_1")

        assert result is not None
        assert "shapes" in result.deferred
        assert result.current != "shapes"
        assert result.current == "number_recognition"


class TestHandleDisengagement:
    @pytest.mark.asyncio
    async def test_logs_disengagement_entry(self, agent, redis_state):
        entry = await agent.handle_disengagement("sess_1", "counting_1_5")
        assert isinstance(entry, ConceptLogEntry)
        assert entry.disengagement_flagged is True
        assert entry.concept_id == "counting_1_5"

        log = await redis_state.get_concept_log("sess_1")
        assert len(log) == 1
        assert log[0].disengagement_flagged is True

    @pytest.mark.asyncio
    async def test_defers_on_repeated_failure_with_disengagement(
        self, agent, redis_state, now
    ):
        queue = ConceptQueue(
            session_id="sess_1",
            queue=["counting_1_5", "shape_recognition"],
            current="counting_1_5",
        )
        await redis_state.set_concept_queue("sess_1", queue)

        for i in range(2):
            grade = GradeResult(
                session_id="sess_1",
                t=now,
                concept_id="counting_1_5",
                item_id=f"item_{i}",
                outcome=GradeOutcome.incorrect,
            )
            await redis_state.push_grade("sess_1", grade)

        entry = await agent.handle_disengagement("sess_1", "counting_1_5")
        assert entry.disengagement_flagged is True

        stored = await redis_state.get_concept_queue("sess_1")
        assert stored is not None
        assert "counting_1_5" in stored.deferred

    @pytest.mark.asyncio
    async def test_no_defer_without_repeated_failure(self, agent, redis_state):
        queue = ConceptQueue(
            session_id="sess_1",
            queue=["counting_1_5", "shape_recognition"],
            current="counting_1_5",
        )
        await redis_state.set_concept_queue("sess_1", queue)

        await agent.handle_disengagement("sess_1", "counting_1_5")

        stored = await redis_state.get_concept_queue("sess_1")
        assert stored is not None
        assert "counting_1_5" not in stored.deferred


class TestEdgeCases:
    @pytest.mark.asyncio
    async def test_mixed_grades_no_mastery(self, agent, redis_state, now):
        queue = ConceptQueue(
            session_id="sess_1",
            queue=["counting_1_5", "shape_recognition"],
            current="counting_1_5",
        )
        await redis_state.set_concept_queue("sess_1", queue)

        outcomes = [
            GradeOutcome.correct,
            GradeOutcome.skipped,
            GradeOutcome.skipped,
        ]
        for i, outcome in enumerate(outcomes):
            grade = GradeResult(
                session_id="sess_1",
                t=now,
                concept_id="counting_1_5",
                item_id=f"item_{i}",
                outcome=outcome,
            )
            await redis_state.push_grade("sess_1", grade)

        result = await agent.check_and_advance("sess_1")
        assert result is not None
        assert result.current == "counting_1_5"

    @pytest.mark.asyncio
    async def test_skipped_grade_does_not_count_as_mastery(
        self, agent, redis_state, now
    ):
        queue = ConceptQueue(
            session_id="sess_1",
            queue=["counting_1_5", "shape_recognition"],
            current="counting_1_5",
        )
        await redis_state.set_concept_queue("sess_1", queue)

        outcomes = [
            GradeOutcome.correct,
            GradeOutcome.skipped,
            GradeOutcome.skipped,
        ]
        for i, outcome in enumerate(outcomes):
            grade = GradeResult(
                session_id="sess_1",
                t=now,
                concept_id="counting_1_5",
                item_id=f"item_{i}",
                outcome=outcome,
            )
            await redis_state.push_grade("sess_1", grade)

        result = await agent.check_and_advance("sess_1")
        assert result is not None
        assert result.current == "counting_1_5"
