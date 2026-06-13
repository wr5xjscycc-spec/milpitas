from __future__ import annotations

from datetime import datetime, timezone

import pytest
from fakeredis.aioredis import FakeRedis

from echomind.gamification.engine import GamificationEngine
from echomind.schemas.enums import GradeOutcome
from echomind.schemas.gamification import (
    LEVEL_NAMES,
    ComboEvent,
    PowerUpType,
    StarType,
)
from echomind.schemas.models import GradeResult


@pytest.fixture
def redis():
    return FakeRedis()


@pytest.fixture
def engine(redis):
    return GamificationEngine(redis)


def _grade(
    session_id: str,
    concept_id: str,
    outcome: GradeOutcome,
    latency_ms: int | None = None,
    t: datetime | None = None,
) -> GradeResult:
    return GradeResult(
        session_id=session_id,
        t=t or datetime.now(timezone.utc),
        concept_id=concept_id,
        item_id="test-item",
        outcome=outcome,
        latency_ms=latency_ms,
    )


class TestLightningStar:
    async def test_lightning_star(self, engine: GamificationEngine, redis):
        sid = "session-1"
        cid = "child-1"

        events = await engine.on_grade(
            sid,
            cid,
            _grade(sid, "concept-1", GradeOutcome.correct, latency_ms=2000),
            0,
        )

        lightning_events = [e for e in events if e.reward_type == StarType.lightning]
        assert len(lightning_events) == 1
        assert lightning_events[0].value == 20

    async def test_no_lightning_on_slow(self, engine: GamificationEngine):
        sid = "session-1"
        cid = "child-1"

        events = await engine.on_grade(
            sid,
            cid,
            _grade(sid, "concept-1", GradeOutcome.correct, latency_ms=5000),
            0,
        )

        lightning_events = [e for e in events if e.reward_type == StarType.lightning]
        assert len(lightning_events) == 0


class TestHatTrick:
    async def test_hat_trick(self, engine: GamificationEngine):
        sid = "session-1"
        cid = "child-1"

        await engine.on_grade(
            sid, cid, _grade(sid, "c-1", GradeOutcome.correct), 0
        )
        await engine.on_grade(
            sid, cid, _grade(sid, "c-2", GradeOutcome.correct), 0
        )
        events = await engine.on_grade(
            sid, cid, _grade(sid, "c-3", GradeOutcome.correct), 0
        )

        ht_events = [e for e in events if e.reward_type == StarType.hat_trick]
        assert len(ht_events) == 1
        assert ht_events[0].value == 50

class TestPowerUpGrantedOnHatTrick:
    async def test_shield_granted_on_hat_trick(
        self, engine: GamificationEngine, redis
    ):
        sid = "session-1"
        cid = "child-1"

        await engine.on_grade(
            sid, cid, _grade(sid, "c-1", GradeOutcome.correct), 0
        )
        await engine.on_grade(
            sid, cid, _grade(sid, "c-2", GradeOutcome.correct), 0
        )
        await engine.on_grade(
            sid, cid, _grade(sid, "c-3", GradeOutcome.correct), 0
        )

        raw = await redis.lrange(f"game:{sid}:powerups", 0, -1)
        decoded = [r.decode() if isinstance(r, bytes) else r for r in raw]
        shields = [r for r in decoded if PowerUpType.shield.value in r]
        assert len(shields) >= 1


class TestComboEvent:
    async def test_combo_event(self, engine: GamificationEngine, redis):
        sid = "session-1"
        cid = "child-1"

        pubsub = redis.pubsub()
        await pubsub.subscribe(f"game:{sid}:combos")

        for i in range(4):
            await engine.on_grade(
                sid, cid, _grade(sid, f"c-{i}", GradeOutcome.correct, latency_ms=500), 0
            )

        events = await engine.on_grade(
            sid, cid, _grade(sid, "c-5", GradeOutcome.correct, latency_ms=500), 0
        )

        speed_events = [e for e in events if e.reward_type == StarType.speed]
        streak_events = [e for e in events if e.reward_type == StarType.streak]
        assert len(speed_events) >= 1
        assert len(streak_events) >= 1

        import asyncio
        combo_found = False
        for _ in range(20):
            msg = await pubsub.get_message(timeout=0.1)
            if msg is None:
                await asyncio.sleep(0.01)
                continue
            if msg["type"] != "message":
                continue
            data = msg["data"]
            if isinstance(data, bytes):
                data = data.decode()
            try:
                combo = ComboEvent.model_validate_json(data)
                if combo.session_id == sid and combo.child_id == cid:
                    combo_found = True
                    assert StarType.streak in combo.stars
                    assert StarType.speed in combo.stars
                    assert combo.total_value > 0
                    assert combo.final_value > 0
                    break
            except Exception:
                pass

        assert combo_found, "ComboEvent was not published to the combos channel"
        await pubsub.unsubscribe()
        await pubsub.aclose()


class TestLevelName:
    async def test_level_name_seedling(self, engine: GamificationEngine, redis):
        cid = "child-1"
        state = await engine.get_game_state(cid)
        assert state.level == 0
        assert state.level_name == LEVEL_NAMES[0]

    async def test_level_name_sprout(self, engine: GamificationEngine, redis):
        cid = "child-1"
        await redis.set(f"game:{cid}:total_stars", 150)
        state = await engine.get_game_state(cid)
        assert state.level == 1
        assert state.level_name == LEVEL_NAMES[1]

    async def test_level_name_champion(self, engine: GamificationEngine, redis):
        cid = "child-1"
        await redis.set(f"game:{cid}:total_stars", 1200)
        state = await engine.get_game_state(cid)
        assert state.level == 10
        assert state.level_name == LEVEL_NAMES[10]


class TestRewardMessage:
    async def test_reward_message_not_empty_on_star(
        self, engine: GamificationEngine
    ):
        sid = "session-1"
        cid = "child-1"

        events = await engine.on_grade(
            sid,
            cid,
            _grade(sid, "concept-1", GradeOutcome.correct, latency_ms=500),
            0,
        )

        for e in events:
            assert e.message != "", f"Empty message for {e.reward_type}"

    async def test_reward_message_on_focus(self, engine: GamificationEngine, redis):
        from echomind.schemas.models import EngagementSample

        sid = "session-1"
        cid = "child-1"

        for _ in range(10):
            sample = EngagementSample(
                session_id=sid,
                t=datetime.now(timezone.utc),
                score=0.8,
                baseline=0.5,
                vocal_energy=0.3,
            )
            await engine.on_engagement_sample(sid, cid, sample)

        state = await engine.get_game_state(cid, session_id=sid)
        assert state.session_stars >= 10
