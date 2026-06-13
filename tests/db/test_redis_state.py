from datetime import datetime, timezone

import pytest
from fakeredis.aioredis import FakeRedis

from echomind.db.redis_state import RedisState
from echomind.schemas.enums import (
    GradeOutcome,
    InterventionTrigger,
    ModalityChannel,
)
from echomind.schemas.models import (
    ConceptLogEntry,
    ConceptQueue,
    EngagementSample,
    GradeResult,
    InterventionRecord,
    ModalityShift,
)


@pytest.fixture
def redis_state():
    fake = FakeRedis()
    return RedisState(fake)


class TestRedisState:
    @pytest.mark.asyncio
    async def test_set_and_get_session_state(self, redis_state):
        await redis_state.set_session_state(
            "sess_1",
            score="0.75",
            baseline="0.5",
            phase="active",
            current_concept="counting_1_5",
            last_intervention_t="2026-06-13T10:00:00Z",
            cooldown_until="2026-06-13T10:01:00Z",
            unknown_field="should be ignored",
        )
        state = await redis_state.get_session_state("sess_1")
        assert state is not None
        assert state["score"] == "0.75"
        assert state["baseline"] == "0.5"
        assert state["phase"] == "active"
        assert "unknown_field" not in state

    @pytest.mark.asyncio
    async def test_get_session_state_missing(self, redis_state):
        state = await redis_state.get_session_state("nonexistent")
        assert state is None

    @pytest.mark.asyncio
    async def test_push_and_get_engagement(self, redis_state):
        t = datetime.now(timezone.utc)
        sample = EngagementSample(
            session_id="sess_1", t=t, score=0.75, baseline=0.5, vocal_energy=0.3
        )
        await redis_state.push_engagement("sess_1", sample)
        items = await redis_state.get_engagement_log("sess_1")
        assert len(items) == 1
        assert items[0].score == 0.75

    @pytest.mark.asyncio
    async def test_push_and_get_interventions(self, redis_state):
        t = datetime.now(timezone.utc)
        record = InterventionRecord(
            session_id="sess_1",
            t=t,
            channel=ModalityChannel.quiet_reset,
            intensity=0.8,
            triggered_by=InterventionTrigger.hard_floor,
            engagement_before=0.12,
        )
        await redis_state.push_intervention("sess_1", record)
        items = await redis_state.get_intervention_log("sess_1")
        assert len(items) == 1
        assert items[0].triggered_by == InterventionTrigger.hard_floor

    @pytest.mark.asyncio
    async def test_push_and_get_concept_log(self, redis_state):
        t = datetime.now(timezone.utc)
        entry = ConceptLogEntry(
            session_id="sess_1",
            t=t,
            concept_id="counting_1_5",
            disengagement_flagged=True,
        )
        await redis_state.push_concept_log("sess_1", entry)
        items = await redis_state.get_concept_log("sess_1")
        assert len(items) == 1
        assert items[0].disengagement_flagged is True

    @pytest.mark.asyncio
    async def test_push_and_get_grades(self, redis_state):
        t = datetime.now(timezone.utc)
        result = GradeResult(
            session_id="sess_1",
            t=t,
            concept_id="counting_1_5",
            item_id="item_001",
            outcome=GradeOutcome.correct,
        )
        await redis_state.push_grade("sess_1", result)
        items = await redis_state.get_grade_log("sess_1")
        assert len(items) == 1
        assert items[0].outcome == GradeOutcome.correct

    @pytest.mark.asyncio
    async def test_set_and_get_concept_queue(self, redis_state):
        queue = ConceptQueue(
            session_id="sess_1",
            queue=["counting_1_5", "shape_recognition"],
            current="counting_1_5",
        )
        await redis_state.set_concept_queue("sess_1", queue)
        restored = await redis_state.get_concept_queue("sess_1")
        assert restored is not None
        assert restored.queue == ["counting_1_5", "shape_recognition"]
        assert restored.current == "counting_1_5"

    @pytest.mark.asyncio
    async def test_get_concept_queue_missing(self, redis_state):
        queue = await redis_state.get_concept_queue("nonexistent")
        assert queue is None

    @pytest.mark.asyncio
    async def test_publish_modality_shift(self, redis_state):
        t = datetime.now(timezone.utc)
        shift = ModalityShift(
            session_id="sess_1",
            t=t,
            channel=ModalityChannel.rhythm_led,
            intensity=0.8,
            reason="engagement drop",
            triggered_by=InterventionTrigger.debounce,
        )
        await redis_state.publish_modality_shift("sess_1", shift)
