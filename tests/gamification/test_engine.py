from __future__ import annotations

from datetime import datetime, timezone

import pytest
from fakeredis.aioredis import FakeRedis

from echomind.gamification.engine import (
    GamificationEngine,
    xp_level_name,
    xp_to_next_level,
)
from echomind.schemas.enums import GradeOutcome
from echomind.schemas.gamification import StarType
from echomind.schemas.models import EngagementSample, GradeResult


@pytest.fixture
def redis():
    return FakeRedis()


@pytest.fixture
def engine(redis):
    return GamificationEngine(redis)


def _sample(
    session_id: str, score: float, t: datetime | None = None
) -> EngagementSample:
    return EngagementSample(
        session_id=session_id,
        t=t or datetime.now(timezone.utc),
        score=score,
        baseline=0.5,
        vocal_energy=0.3,
    )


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


class TestFocusWindow:
    async def test_emits_focus_star_after_10_high_samples(
        self, engine: GamificationEngine, redis
    ):
        sid = "session-1"
        cid = "child-1"

        events = []
        for i in range(10):
            result = await engine.on_engagement_sample(sid, cid, _sample(sid, 0.8))
            events.extend(result)

        assert len(events) == 1
        assert events[0].reward_type == StarType.focus
        assert events[0].value == 10
        assert events[0].session_id == sid
        assert events[0].child_id == cid

        multiplier = float(await redis.get(f"game:{sid}:multiplier") or 1.0)
        assert multiplier == 1.25

    async def test_multiplier_increases_with_consecutive_windows(
        self, engine: GamificationEngine, redis
    ):
        sid = "session-1"
        cid = "child-1"

        for _ in range(10):
            await engine.on_engagement_sample(sid, cid, _sample(sid, 0.8))

        for _ in range(10):
            await engine.on_engagement_sample(sid, cid, _sample(sid, 0.8))

        multiplier = float(await redis.get(f"game:{sid}:multiplier") or 1.0)
        assert multiplier == 1.5

    async def test_multiplier_resets_on_low_engagement(
        self, engine: GamificationEngine, redis
    ):
        sid = "session-1"
        cid = "child-1"

        for _ in range(9):
            await engine.on_engagement_sample(sid, cid, _sample(sid, 0.8))

        await engine.on_engagement_sample(sid, cid, _sample(sid, 0.2))

        events = []
        for _ in range(10):
            result = await engine.on_engagement_sample(sid, cid, _sample(sid, 0.8))
            events.extend(result)

        assert len(events) == 1
        assert events[0].reward_type == StarType.focus

        multiplier = float(await redis.get(f"game:{sid}:multiplier") or 1.0)
        assert multiplier == 1.25


class TestCorrectStreak:
    async def test_emits_streak_star_at_5_correct(self, engine: GamificationEngine):
        sid = "session-1"
        cid = "child-1"

        for i in range(4):
            await engine.on_grade(
                sid, cid, _grade(sid, f"concept-{i}", GradeOutcome.correct), 0
            )

        events = await engine.on_grade(
            sid,
            cid,
            _grade(sid, "concept-5", GradeOutcome.correct, latency_ms=500),
            0,
        )

        streak_events = [e for e in events if e.reward_type == StarType.streak]
        assert len(streak_events) == 1
        assert streak_events[0].value == 20 * 5

    async def test_streak_resets_on_incorrect(self, engine: GamificationEngine):
        sid = "session-1"
        cid = "child-1"

        for i in range(4):
            await engine.on_grade(
                sid, cid, _grade(sid, f"concept-{i}", GradeOutcome.correct), 0
            )

        await engine.on_grade(sid, cid, _grade(sid, "bad", GradeOutcome.incorrect), 0)

        for i in range(4):
            await engine.on_grade(
                sid, cid, _grade(sid, f"concept-b-{i}", GradeOutcome.correct), 0
            )

        events = await engine.on_grade(
            sid,
            cid,
            _grade(sid, "concept-b-5", GradeOutcome.correct),
            0,
        )

        streak_events = [e for e in events if e.reward_type == StarType.streak]
        assert len(streak_events) == 1
        assert streak_events[0].value == 20 * 5


class TestSpeedStar:
    async def test_speed_star_on_fast_correct(self, engine: GamificationEngine):
        sid = "session-1"
        cid = "child-1"

        events = await engine.on_grade(
            sid,
            cid,
            _grade(sid, "concept-1", GradeOutcome.correct, latency_ms=5000),
            0,
        )

        speed_events = [e for e in events if e.reward_type == StarType.speed]
        assert len(speed_events) == 1
        assert speed_events[0].value == 15

    async def test_no_speed_star_on_slow_correct(self, engine: GamificationEngine):
        sid = "session-1"
        cid = "child-1"

        events = await engine.on_grade(
            sid,
            cid,
            _grade(sid, "concept-1", GradeOutcome.correct, latency_ms=15000),
            0,
        )

        speed_events = [e for e in events if e.reward_type == StarType.speed]
        assert len(speed_events) == 0


class TestBraveStar:
    async def test_brave_star_on_deep_concept(self, engine: GamificationEngine):
        sid = "session-1"
        cid = "child-1"

        events = await engine.on_grade(
            sid,
            cid,
            _grade(sid, "deep-concept", GradeOutcome.correct),
            2,
        )

        brave_events = [e for e in events if e.reward_type == StarType.brave]
        assert len(brave_events) == 1
        assert brave_events[0].value == 25

    async def test_no_brave_star_on_shallow_concept(self, engine: GamificationEngine):
        sid = "session-1"
        cid = "child-1"

        events = await engine.on_grade(
            sid,
            cid,
            _grade(sid, "simple-concept", GradeOutcome.correct),
            0,
        )

        brave_events = [e for e in events if e.reward_type == StarType.brave]
        assert len(brave_events) == 0


class TestComeback:
    async def test_comeback_star_after_incorrect_then_correct(
        self, engine: GamificationEngine
    ):
        sid = "session-1"
        cid = "child-1"

        await engine.on_grade(
            sid,
            cid,
            _grade(sid, "same-concept", GradeOutcome.incorrect),
            0,
        )

        events = await engine.on_grade(
            sid,
            cid,
            _grade(sid, "same-concept", GradeOutcome.correct),
            0,
        )

        comeback_events = [e for e in events if e.reward_type == StarType.comeback]
        assert len(comeback_events) == 1
        assert comeback_events[0].value == 30

    async def test_no_comeback_on_first_attempt(self, engine: GamificationEngine):
        sid = "session-1"
        cid = "child-1"

        events = await engine.on_grade(
            sid,
            cid,
            _grade(sid, "new-concept", GradeOutcome.correct),
            0,
        )

        comeback_events = [e for e in events if e.reward_type == StarType.comeback]
        assert len(comeback_events) == 0


class TestBadgeUnlock:
    async def test_seedling_badge_at_10_stars(self, engine: GamificationEngine, redis):
        cid = "child-1"

        await redis.set(f"game:{cid}:total_stars", 10)
        await engine._check_badges(cid)

        state = await engine.get_game_state(cid)
        assert "seedling" in state.badges

    async def test_sprout_badge_at_50_stars(self, engine: GamificationEngine, redis):
        cid = "child-1"

        await redis.set(f"game:{cid}:total_stars", 50)
        await engine._check_badges(cid)

        state = await engine.get_game_state(cid)
        assert "sprout" in state.badges

    async def test_explorer_badge_at_100_stars(self, engine: GamificationEngine, redis):
        cid = "child-1"

        await redis.set(f"game:{cid}:total_stars", 100)
        await engine._check_badges(cid)

        state = await engine.get_game_state(cid)
        assert "explorer" in state.badges

    async def test_champion_badge_at_500_stars(self, engine: GamificationEngine, redis):
        cid = "child-1"

        await redis.set(f"game:{cid}:total_stars", 500)
        await engine._check_badges(cid)

        state = await engine.get_game_state(cid)
        assert "champion" in state.badges


class TestFlushSession:
    async def test_does_not_double_count_total_stars(
        self, engine: GamificationEngine, redis
    ):
        sid = "session-1"
        cid = "child-1"

        await redis.set(f"game:{sid}:session_stars", 75)
        await redis.set(f"game:{cid}:total_stars", 25)

        await engine.flush_session(sid, cid)

        total = int(await redis.get(f"game:{cid}:total_stars") or 0)
        assert total == 25

    async def test_flush_clears_session_keys(self, engine: GamificationEngine, redis):
        sid = "session-1"
        cid = "child-1"

        await redis.set(f"game:{sid}:session_stars", 50)
        await redis.set(f"game:{sid}:focus_streak", 5)
        await redis.set(f"game:{sid}:correct_streak", 3)
        await redis.set(f"game:{sid}:multiplier", "2.0")
        await redis.set(f"game:{sid}:focus_windows", 3)

        await engine.flush_session(sid, cid)

        assert await redis.get(f"game:{sid}:session_stars") is None
        assert await redis.get(f"game:{sid}:focus_streak") is None
        assert await redis.get(f"game:{sid}:correct_streak") is None
        assert await redis.get(f"game:{sid}:multiplier") is None
        assert await redis.get(f"game:{sid}:focus_windows") is None


def test_xp_level_helpers() -> None:
    assert xp_level_name(0) == "Seedling"
    assert xp_level_name(49) == "Seedling"
    assert xp_level_name(50) == "Explorer"
    assert xp_level_name(149) == "Explorer"
    assert xp_level_name(150) == "Thinker"
    assert xp_level_name(349) == "Thinker"
    assert xp_level_name(350) == "Scholar"
    assert xp_level_name(699) == "Scholar"
    assert xp_level_name(700) == "Champion"
    assert xp_level_name(1199) == "Champion"
    assert xp_level_name(1200) == "Genius"

    assert xp_to_next_level(0) == 50
    assert xp_to_next_level(49) == 1
    assert xp_to_next_level(50) == 100
    assert xp_to_next_level(150) == 200
    assert xp_to_next_level(1200) == 0
    assert xp_to_next_level(2000) == 0


class TestGetGameState:
    async def test_returns_correct_state(self, engine: GamificationEngine, redis):
        cid = "child-1"
        sid = "session-1"

        await redis.set(f"game:{cid}:total_stars", 150)
        await redis.set(f"game:{sid}:session_stars", 20)
        await redis.set(f"game:{sid}:focus_streak", 3)
        await redis.set(f"game:{sid}:correct_streak", 4)
        await redis.set(f"game:{sid}:multiplier", "2.0")

        state = await engine.get_game_state(cid, session_id=sid)

        assert state.child_id == cid
        assert state.total_stars == 150
        assert state.session_stars == 20
        assert state.focus_streak == 3
        assert state.correct_streak == 4
        assert state.multiplier == 2.0
        assert state.level == 1
        assert state.badges == []

    async def test_level_derived_from_total_stars(
        self, engine: GamificationEngine, redis
    ):
        cid = "child-1"

        await redis.set(f"game:{cid}:total_stars", 250)
        state = await engine.get_game_state(cid)
        assert state.level == 2

        await redis.set(f"game:{cid}:total_stars", 999)
        state = await engine.get_game_state(cid)
        assert state.level == 9

        await redis.set(f"game:{cid}:total_stars", 1200)
        state = await engine.get_game_state(cid)
        assert state.level == 10

    async def test_without_session_returns_defaults(
        self, engine: GamificationEngine, redis
    ):
        cid = "child-1"
        await redis.set(f"game:{cid}:total_stars", 50)

        state = await engine.get_game_state(cid)

        assert state.session_stars == 0
        assert state.focus_streak == 0
        assert state.correct_streak == 0
        assert state.multiplier == 1.0


class TestApiGameState:
    async def test_get_game_state_endpoint(self, engine: GamificationEngine, redis):
        from fastapi.testclient import TestClient

        from echomind.api.app import app, get_runtime

        cid = "child-1"
        await redis.set(f"game:{cid}:total_stars", 75)
        await redis.sadd(f"game:{cid}:badges", "seedling", "sprout")

        class StubRuntime:
            _gamification = engine

        def override():
            return StubRuntime()

        app.dependency_overrides[get_runtime] = override
        try:
            client = TestClient(app)
            resp = client.get(f"/children/{cid}/game-state")
            assert resp.status_code == 200
            data = resp.json()
            assert data["child_id"] == cid
            assert data["total_stars"] == 75
            assert data["level"] == 0
            assert "seedling" in data["badges"]
            assert "sprout" in data["badges"]
        finally:
            app.dependency_overrides.pop(get_runtime, None)
