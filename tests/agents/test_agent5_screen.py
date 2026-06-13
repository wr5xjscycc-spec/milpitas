import json
import math
from datetime import datetime, timezone

import fakeredis.aioredis
import pytest

from echomind.agents.agent5_screen import ScreenMonitorAgent
from echomind.schemas.models import (
    ScreenEventType,
    ScreenFrame,
    ZoneType,
)


def _frame(zone, event_type=ScreenEventType.move, is_correct=False, dwell_ms=0):
    return ScreenFrame(
        session_id="s1",
        t=datetime.now(timezone.utc),
        zone=zone,
        event_type=event_type,
        x_pct=0.5,
        y_pct=0.5,
        dwell_ms=dwell_ms,
        is_correct_zone=is_correct,
    )


@pytest.fixture
def redis():
    return fakeredis.aioredis.FakeRedis()


@pytest.mark.asyncio
async def test_single_correct_click(redis):
    agent = ScreenMonitorAgent(redis)
    frame = _frame(ZoneType.answer_zone, ScreenEventType.click, is_correct=True)
    sample = await agent.process_frame(frame)
    assert sample.zone_accuracy == 1.0
    assert sample.miss_rate == 0.0


@pytest.mark.asyncio
async def test_all_distractor_clicks(redis):
    agent = ScreenMonitorAgent(redis)
    for _ in range(3):
        frame = _frame(ZoneType.distractor, ScreenEventType.click, is_correct=False)
        sample = await agent.process_frame(frame)
    assert sample.miss_rate == 1.0
    assert sample.zone_accuracy == 0.0


@pytest.mark.asyncio
async def test_single_zone_entropy_is_zero(redis):
    agent = ScreenMonitorAgent(redis)
    for _ in range(5):
        frame = _frame(ZoneType.answer_zone, ScreenEventType.move)
        sample = await agent.process_frame(frame)
    assert sample.cursor_entropy == 0.0


@pytest.mark.asyncio
async def test_all_zones_entropy_is_one(redis):
    agent = ScreenMonitorAgent(redis)
    zones = list(ZoneType)
    for z in zones:
        frame = _frame(z, ScreenEventType.move)
        sample = await agent.process_frame(frame)
    assert sample.cursor_entropy == pytest.approx(1.0, abs=0.05)


@pytest.mark.asyncio
async def test_screen_latest_written_to_redis(redis):
    agent = ScreenMonitorAgent(redis)
    frame = _frame(ZoneType.answer_zone, ScreenEventType.click, is_correct=True)
    await agent.process_frame(frame)
    raw = await redis.get("session:s1:screen_latest")
    assert raw is not None
    data = json.loads(raw)
    assert data["zone_accuracy"] == 1.0


@pytest.mark.asyncio
async def test_dominant_zone_by_dwell(redis):
    agent = ScreenMonitorAgent(redis)
    await agent.process_frame(_frame(ZoneType.character, ScreenEventType.dwell, dwell_ms=500))
    await agent.process_frame(_frame(ZoneType.answer_zone, ScreenEventType.dwell, dwell_ms=100))
    sample = await agent.process_frame(_frame(ZoneType.idle, ScreenEventType.move))
    assert sample.dominant_zone == ZoneType.character
