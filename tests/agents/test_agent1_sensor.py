from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fakeredis.aioredis import FakeRedis

from echomind.agents.agent1_sensor import SensorAgent
from echomind.db.redis_state import RedisState
from echomind.schemas.models import SignalFrame, TouchEvent


@pytest.fixture
def redis_state():
    return RedisState(FakeRedis())


@pytest.fixture
def sensor(redis_state):
    return SensorAgent(redis_state, baseline_duration_s=90.0)


class TestSensorAgentBaseline:
    @pytest.mark.asyncio
    async def test_baseline_phase_returns_samples_with_05_score(self, sensor):
        t0 = datetime.now(timezone.utc)
        frames = [
            SignalFrame(
                session_id="sess_1",
                t=t0 + timedelta(seconds=i),
                vocal_energy_rms=0.3 + i * 0.01,
                vad_speech_prob=0.6 + i * 0.01,
            )
            for i in range(3)
        ]
        for f in frames:
            sensor.ingest(f)

        sample = await sensor.tick(t0 + timedelta(seconds=3))
        assert sample is not None
        assert sample.is_baseline_phase is True
        assert sample.score == 0.5
        assert sample.session_id == "sess_1"

    @pytest.mark.asyncio
    async def test_baseline_completes_after_duration(self, sensor):
        t0 = datetime.now(timezone.utc)
        frames = [
            SignalFrame(
                session_id="sess_1",
                t=t0 + timedelta(seconds=i),
                vocal_energy_rms=0.3,
                vad_speech_prob=0.6,
            )
            for i in range(3)
        ]
        for f in frames:
            sensor.ingest(f)

        tick_time = t0 + timedelta(seconds=90)
        sample = await sensor.tick(tick_time)
        assert sample is not None
        assert sample.is_baseline_phase is False
        assert sensor.is_baseline_phase is False

    @pytest.mark.asyncio
    async def test_baseline_persists_to_redis(self, sensor, redis_state):
        t0 = datetime.now(timezone.utc)
        frame = SignalFrame(
            session_id="sess_1",
            t=t0,
            vocal_energy_rms=0.3,
            vad_speech_prob=0.6,
        )
        sensor.ingest(frame)
        await sensor.tick(t0 + timedelta(seconds=3))

        logged = await redis_state.get_engagement_log("sess_1")
        assert len(logged) == 1
        assert logged[0].score == 0.5

        state = await redis_state.get_session_state("sess_1")
        assert state is not None
        assert state["phase"] == "baseline"

    @pytest.mark.asyncio
    async def test_empty_frames_returns_none(self, sensor):
        sample = await sensor.tick(datetime.now(timezone.utc))
        assert sample is None

    @pytest.mark.asyncio
    async def test_baseline_property_true_during_calibration(self, sensor):
        assert sensor.is_baseline_phase is True


class TestSensorAgentScoreComputation:
    @pytest.mark.asyncio
    async def test_high_vocal_energy_yields_high_score(self):
        redis_state = RedisState(FakeRedis())
        sensor = SensorAgent(redis_state, baseline_duration_s=0.0)
        t0 = datetime.now(timezone.utc)

        baseline_frames = [
            SignalFrame(
                session_id="sess_1",
                t=t0 + timedelta(seconds=i),
                vocal_energy_rms=0.2,
                vad_speech_prob=0.4,
            )
            for i in range(2)
        ]
        for f in baseline_frames:
            sensor.ingest(f)
        await sensor.tick(t0 + timedelta(seconds=0))

        high_energy = SignalFrame(
            session_id="sess_1",
            t=t0 + timedelta(seconds=4),
            vocal_energy_rms=0.8,
            vad_speech_prob=0.9,
        )
        sensor.ingest(high_energy)
        sample = await sensor.tick(t0 + timedelta(seconds=6))

        assert sample is not None
        assert sample.is_baseline_phase is False
        assert sample.score > 0.6

    @pytest.mark.asyncio
    async def test_low_vocal_energy_yields_low_score(self):
        redis_state = RedisState(FakeRedis())
        sensor = SensorAgent(redis_state, baseline_duration_s=0.0)
        t0 = datetime.now(timezone.utc)

        base = SignalFrame(
            session_id="sess_1",
            t=t0,
            vocal_energy_rms=0.5,
            vad_speech_prob=0.7,
        )
        sensor.ingest(base)
        await sensor.tick(t0)

        low = SignalFrame(
            session_id="sess_1",
            t=t0 + timedelta(seconds=3),
            vocal_energy_rms=0.05,
            vad_speech_prob=0.1,
        )
        sensor.ingest(low)
        sample = await sensor.tick(t0 + timedelta(seconds=4))

        assert sample is not None
        assert sample.score < 0.5

    @pytest.mark.asyncio
    async def test_latency_included_in_sample(self):
        redis_state = RedisState(FakeRedis())
        sensor = SensorAgent(redis_state, baseline_duration_s=0.0)
        t0 = datetime.now(timezone.utc)
        prompt_t = t0 + timedelta(seconds=1)
        interact_t = prompt_t + timedelta(milliseconds=500)

        base = SignalFrame(
            session_id="sess_1", t=t0, vocal_energy_rms=0.3, vad_speech_prob=0.5
        )
        sensor.ingest(base)
        await sensor.tick(t0)

        late = SignalFrame(
            session_id="sess_1",
            t=t0 + timedelta(seconds=4),
            vocal_energy_rms=0.3,
            vad_speech_prob=0.5,
            prompt_shown_at=prompt_t,
            first_interaction_at=interact_t,
        )
        sensor.ingest(late)
        sample = await sensor.tick(t0 + timedelta(seconds=6))

        assert sample is not None
        assert sample.response_latency_ms is not None
        assert sample.response_latency_ms == 500.0

    @pytest.mark.asyncio
    async def test_tap_variance_included_in_sample(self):
        redis_state = RedisState(FakeRedis())
        sensor = SensorAgent(redis_state, baseline_duration_s=0.0)
        t0 = datetime.now(timezone.utc)

        base = SignalFrame(
            session_id="sess_1", t=t0, vocal_energy_rms=0.3, vad_speech_prob=0.5
        )
        sensor.ingest(base)
        await sensor.tick(t0)

        touches = [TouchEvent(ts=t0 + timedelta(seconds=4 + i * 0.1)) for i in range(5)]
        tapped = SignalFrame(
            session_id="sess_1",
            t=t0 + timedelta(seconds=8),
            vocal_energy_rms=0.3,
            vad_speech_prob=0.5,
            touch_events=touches,
        )
        sensor.ingest(tapped)
        sample = await sensor.tick(t0 + timedelta(seconds=9))

        assert sample is not None
        assert sample.tap_tempo_variance is not None
        assert sample.tap_tempo_variance >= 0

    @pytest.mark.asyncio
    async def test_no_latency_data_returns_none_fields(self):
        redis_state = RedisState(FakeRedis())
        sensor = SensorAgent(redis_state, baseline_duration_s=0.0)
        t0 = datetime.now(timezone.utc)

        base = SignalFrame(
            session_id="sess_1", t=t0, vocal_energy_rms=0.3, vad_speech_prob=0.5
        )
        sensor.ingest(base)
        await sensor.tick(t0)

        no_latency = SignalFrame(
            session_id="sess_1",
            t=t0 + timedelta(seconds=4),
            vocal_energy_rms=0.3,
            vad_speech_prob=0.5,
        )
        sensor.ingest(no_latency)
        sample = await sensor.tick(t0 + timedelta(seconds=6))

        assert sample is not None
        assert sample.response_latency_ms is None
        assert sample.tap_tempo_variance is None


class TestScreenZoneAccuracy:
    def test_score_with_zone_accuracy_increases_for_correct_zones(self):
        import fakeredis.aioredis
        redis = fakeredis.aioredis.FakeRedis()
        from echomind.db.redis_state import RedisState
        agent = SensorAgent(RedisState(redis))
        agent._baseline_complete = True
        agent._baseline_rms = [0.05]
        agent._baseline_vad = [0.5]

        score_no_screen = agent._compute_score(0.05, 0.5, None, None, zone_accuracy=None)
        score_with_screen = agent._compute_score(0.05, 0.5, None, None, zone_accuracy=1.0)
        assert score_with_screen > score_no_screen

    def test_score_without_screen_data_unchanged(self):
        import fakeredis.aioredis
        from echomind.db.redis_state import RedisState
        redis = fakeredis.aioredis.FakeRedis()
        agent = SensorAgent(RedisState(redis))
        agent._baseline_complete = True
        agent._baseline_rms = [0.05]
        agent._baseline_vad = [0.5]
        score = agent._compute_score(0.05, 0.5, None, None, zone_accuracy=None)
        assert 0.0 <= score <= 1.0


class TestSensorAgentStatePersistence:
    @pytest.mark.asyncio
    async def test_state_updated_on_tick(self, sensor, redis_state):
        t0 = datetime.now(timezone.utc)
        frame = SignalFrame(
            session_id="sess_1",
            t=t0,
            vocal_energy_rms=0.3,
            vad_speech_prob=0.6,
        )
        sensor.ingest(frame)
        await sensor.tick(t0 + timedelta(seconds=3))

        state = await redis_state.get_session_state("sess_1")
        assert state is not None
        assert "score" in state
        assert "baseline" in state
        assert "phase" in state
