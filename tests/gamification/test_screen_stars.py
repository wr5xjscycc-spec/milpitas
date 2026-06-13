from datetime import datetime, timezone

import fakeredis.aioredis
import pytest

from echomind.gamification.engine import GamificationEngine
from echomind.schemas.models import ScreenSample, ZoneType


def _sample(
    zone_accuracy=1.0,
    miss_rate=0.0,
    zones_visited=1,
    click_latency_ms=1000,
    cursor_entropy=0.0,
):
    return ScreenSample(
        session_id="s1",
        t=datetime.now(timezone.utc),
        zone_accuracy=zone_accuracy,
        miss_rate=miss_rate,
        cursor_entropy=cursor_entropy,
        dominant_zone=ZoneType.answer_zone,
        zones_visited=zones_visited,
        click_latency_ms=click_latency_ms,
    )


@pytest.fixture
def redis():
    return fakeredis.aioredis.FakeRedis()


@pytest.mark.asyncio
async def test_zone_ace_fires_on_direct_correct_click(redis):
    engine = GamificationEngine(redis)
    events = await engine.on_screen_sample(
        "s1",
        "child1",
        _sample(zone_accuracy=1.0, zones_visited=1, click_latency_ms=2000),
    )
    types = [e.reward_type for e in events]
    from echomind.schemas.gamification import StarType

    assert StarType.zone_ace in types


@pytest.mark.asyncio
async def test_zone_ace_does_not_fire_when_wandering(redis):
    engine = GamificationEngine(redis)
    events = await engine.on_screen_sample(
        "s1",
        "child1",
        _sample(zone_accuracy=1.0, zones_visited=5, click_latency_ms=2000),
    )
    from echomind.schemas.gamification import StarType

    types = [e.reward_type for e in events]
    assert StarType.zone_ace not in types


@pytest.mark.asyncio
async def test_cursor_explorer_fires_on_four_zones(redis):
    engine = GamificationEngine(redis)
    events = await engine.on_screen_sample(
        "s1",
        "child1",
        _sample(zones_visited=4, zone_accuracy=0.5),
    )
    from echomind.schemas.gamification import StarType

    types = [e.reward_type for e in events]
    assert StarType.cursor_explorer in types


@pytest.mark.asyncio
async def test_hot_streak_zone_fires_after_three_perfect_windows(redis):
    engine = GamificationEngine(redis)
    from echomind.schemas.gamification import StarType

    all_events = []
    for _ in range(3):
        events = await engine.on_screen_sample(
            "s1",
            "child1",
            _sample(zone_accuracy=1.0, zones_visited=1, click_latency_ms=1000),
        )
        all_events.extend(events)
    types = [e.reward_type for e in all_events]
    assert StarType.hot_streak_zone in types


@pytest.mark.asyncio
async def test_hot_streak_zone_resets_on_bad_window(redis):
    engine = GamificationEngine(redis)
    from echomind.schemas.gamification import StarType

    await engine.on_screen_sample("s1", "child1", _sample(zone_accuracy=1.0, zones_visited=1))
    await engine.on_screen_sample("s1", "child1", _sample(zone_accuracy=1.0, zones_visited=1))
    await engine.on_screen_sample("s1", "child1", _sample(zone_accuracy=0.3, zones_visited=1))
    events1 = await engine.on_screen_sample("s1", "child1", _sample(zone_accuracy=1.0, zones_visited=1))
    events2 = await engine.on_screen_sample("s1", "child1", _sample(zone_accuracy=1.0, zones_visited=1))
    types = [e.reward_type for e in events1 + events2]
    assert StarType.hot_streak_zone not in types


@pytest.mark.asyncio
async def test_reward_event_has_message(redis):
    engine = GamificationEngine(redis)
    events = await engine.on_screen_sample(
        "s1",
        "child1",
        _sample(zone_accuracy=1.0, zones_visited=1, click_latency_ms=500),
    )
    assert any(e.message for e in events)
