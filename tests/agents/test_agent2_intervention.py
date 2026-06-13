from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fakeredis.aioredis import FakeRedis

from echomind.agents.agent2_intervention import (
    COOLDOWN_S,
    RECOVERY_WINDOW_S,
    InterventionAgent,
)
from echomind.config import Settings
from echomind.db.redis_state import RedisState
from echomind.llm import LLMRouter
from echomind.schemas.enums import InterventionTrigger, ModalityChannel
from echomind.schemas.models import EngagementSample, ModalityShift


@pytest.fixture
def redis_state():
    return RedisState(FakeRedis())


@pytest.fixture
def agent(redis_state):
    return InterventionAgent(redis_state)


T0 = datetime(2026, 6, 13, 12, 0, 0, tzinfo=timezone.utc)


def _sample(
    session_id: str = "sess_1",
    score: float = 0.8,
    baseline: float = 0.5,
    offset_s: float = 0.0,
) -> EngagementSample:
    return EngagementSample(
        session_id=session_id,
        t=T0 + timedelta(seconds=offset_s),
        score=score,
        baseline=baseline,
        vocal_energy=0.3,
        is_baseline_phase=False,
    )


class TestInterventionNoTrigger:
    @pytest.mark.asyncio
    async def test_high_score_no_intervention(self, agent):
        sample = _sample(score=0.8)
        result = await agent.evaluate(sample)
        assert result is None

    @pytest.mark.asyncio
    async def test_moderate_score_no_intervention(self, agent):
        sample = _sample(score=0.5)
        result = await agent.evaluate(sample)
        assert result is None


class TestInterventionDebounce:
    @pytest.mark.asyncio
    async def test_debounce_fires_after_sustained_low_score(self, agent):
        for i in range(3):
            await agent.evaluate(_sample(score=0.3, offset_s=i * 3.0))
        result = await agent.evaluate(_sample(score=0.3, offset_s=12.0))
        assert result is not None
        assert isinstance(result, ModalityShift)
        assert result.triggered_by == InterventionTrigger.debounce

    @pytest.mark.asyncio
    async def test_debounce_not_fired_on_recovery(self, agent):
        scores = [0.3, 0.3, 0.6, 0.3, 0.3]
        for i, sc in enumerate(scores):
            await agent.evaluate(_sample(score=sc, offset_s=i * 3.0))
        last = await agent.evaluate(_sample(score=0.3, offset_s=15.0))
        assert last is None


class TestInterventionHardFloor:
    @pytest.mark.asyncio
    async def test_hard_floor_fires_on_very_low_score(self, agent):
        result = await agent.evaluate(_sample(score=0.1, offset_s=0.0))
        assert result is not None
        assert result.triggered_by == InterventionTrigger.hard_floor

    @pytest.mark.asyncio
    async def test_hard_floor_has_higher_intensity(self, agent):
        result = await agent.evaluate(_sample(score=0.1, offset_s=0.0))
        assert result is not None
        assert result.intensity >= 0.7


class TestInterventionCooldown:
    @pytest.mark.asyncio
    async def test_cooldown_prevents_frequent_interventions(self, agent):
        first = await agent.evaluate(_sample(score=0.1, offset_s=0.0))
        assert first is not None
        second = await agent.evaluate(_sample(score=0.1, offset_s=10.0))
        assert second is None

    @pytest.mark.asyncio
    async def test_intervention_allowed_after_cooldown(self, agent):
        await agent.evaluate(_sample(score=0.1, offset_s=0.0))
        cooldown = await agent.evaluate(_sample(score=0.3, offset_s=10.0))
        assert cooldown is None
        later = await agent.evaluate(_sample(score=0.1, offset_s=COOLDOWN_S + 5.0))
        assert later is not None


class TestChannelSelection:
    @pytest.mark.asyncio
    async def test_channels_cycle_on_repeated_failures(self, agent):
        result1 = await agent.evaluate(_sample(score=0.1, offset_s=0.0))
        assert result1 is not None
        ch1 = result1.channel
        agent._failed_channels.add(ch1)
        agent._last_intervention_t = None
        result2 = await agent.evaluate(_sample(score=0.1, offset_s=COOLDOWN_S + 5.0))
        assert result2 is not None
        assert result2.channel != ch1

    @pytest.mark.asyncio
    async def test_quiet_reset_as_fallback(self, agent):
        for ch in ModalityChannel:
            agent._failed_channels.add(ch)
        result = await agent.evaluate(_sample(score=0.1, offset_s=0.0))
        assert result is not None
        assert result.channel == ModalityChannel.quiet_reset

    @pytest.mark.asyncio
    async def test_failed_channels_property(self, agent):
        agent._failed_channels.add(ModalityChannel.rhythm_led)
        assert ModalityChannel.rhythm_led in agent.failed_channels


class TestLLMFallback:
    @pytest.fixture
    def mock_llm_router(self):
        settings = Settings(llm_provider="mock")
        return LLMRouter(settings=settings)

    @pytest.mark.asyncio
    async def test_llm_path_used_when_ambiguous(self, redis_state, mock_llm_router):
        agent = InterventionAgent(redis_state, llm_router=mock_llm_router)
        result = await agent.evaluate(_sample(score=0.1, offset_s=0.0))
        assert result is not None
        assert isinstance(result.channel, ModalityChannel)

    @pytest.mark.asyncio
    async def test_llm_returns_valid_channel(self, redis_state, mock_llm_router):
        agent = InterventionAgent(redis_state, llm_router=mock_llm_router)
        for i in range(3):
            await agent.evaluate(_sample(score=0.3, offset_s=i * 3.0))
        result = await agent.evaluate(_sample(score=0.3, offset_s=12.0))
        assert result is not None


class TestRecoveryTracking:
    @pytest.mark.asyncio
    async def test_recovery_detected(self, agent):
        result = await agent.evaluate(_sample(score=0.1, offset_s=0.0))
        assert result is not None
        recovery = await agent.evaluate(_sample(score=0.7, baseline=0.5, offset_s=5.0))
        assert recovery is None
        pending = agent._pending_recovery
        assert pending is not None
        assert pending.recovered is True
        assert pending.recovery_time_s is not None
        assert pending.recovery_time_s > 0

    @pytest.mark.asyncio
    async def test_no_recovery_within_window_marks_failed(self, agent):
        result = await agent.evaluate(_sample(score=0.1, offset_s=0.0))
        assert result is not None
        ch = result.channel
        for offset in range(5, int(RECOVERY_WINDOW_S) + 10, 3):
            await agent.evaluate(
                _sample(score=0.1, baseline=0.5, offset_s=float(offset))
            )
        assert ch in agent.failed_channels

    @pytest.mark.asyncio
    async def test_intervention_record_persisted(self, agent, redis_state):
        await agent.evaluate(_sample(score=0.1, offset_s=0.0))
        log = await redis_state.get_intervention_log("sess_1")
        assert len(log) == 1
        assert log[0].triggered_by == InterventionTrigger.hard_floor
        assert log[0].engagement_before == 0.1


class TestModalityShiftOutput:
    @pytest.mark.asyncio
    async def test_shift_contains_correct_fields(self, agent):
        result = await agent.evaluate(_sample(score=0.1, offset_s=0.0))
        assert result is not None
        assert result.session_id == "sess_1"
        assert isinstance(result.channel, ModalityChannel)
        assert 0.0 <= result.intensity <= 1.0
        assert isinstance(result.reason, str)
        assert isinstance(result.triggered_by, InterventionTrigger)
