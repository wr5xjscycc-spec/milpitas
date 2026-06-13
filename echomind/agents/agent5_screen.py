from __future__ import annotations

import json
import math
from collections import Counter
from datetime import datetime, timezone
from typing import Any

from echomind.schemas.models import ScreenEventType, ScreenFrame, ScreenSample, ZoneType


class ScreenMonitorAgent:
    WINDOW_SIZE = 10

    def __init__(self, redis: Any) -> None:
        self._redis = redis

    async def process_frame(self, frame: ScreenFrame) -> ScreenSample:
        key = f"session:{frame.session_id}:screen_frames"
        await self._redis.rpush(key, frame.model_dump_json())
        await self._redis.ltrim(key, -self.WINDOW_SIZE, -1)

        raw_frames = await self._redis.lrange(key, 0, -1)
        frames = [ScreenFrame.model_validate_json(r) for r in raw_frames]

        sample = self._compute_sample(frame.session_id, frames)

        latest_key = f"session:{frame.session_id}:screen_latest"
        await self._redis.set(latest_key, sample.model_dump_json())
        await self._redis.publish(
            f"session:{frame.session_id}:screen", sample.model_dump_json()
        )

        if sample.miss_rate > 0.6:
            await self._log_miss(frame.session_id, sample.miss_rate)

        return sample

    async def _log_miss(self, session_id: str, miss_rate: float) -> None:
        raw = await self._redis.get(f"session:{session_id}:concept_queue")
        if not raw:
            return
        try:
            data = json.loads(raw)
            items = data.get("queue") or data.get("items") or []
            concept_id = items[0] if items else None
        except (json.JSONDecodeError, IndexError):
            concept_id = None
        if concept_id:
            await self._redis.rpush(
                f"session:{session_id}:zone_miss_log",
                json.dumps({"concept_id": concept_id, "miss_rate": miss_rate}),
            )

    def _compute_sample(self, session_id: str, frames: list[ScreenFrame]) -> ScreenSample:
        now = datetime.now(timezone.utc)
        if not frames:
            return ScreenSample(
                session_id=session_id, t=now,
                zone_accuracy=0.0, miss_rate=0.0, cursor_entropy=0.0,
                dominant_zone=ZoneType.idle, zones_visited=0, click_latency_ms=0,
            )

        clicks = [f for f in frames if f.event_type == ScreenEventType.click]
        correct_clicks = [f for f in clicks if f.is_correct_zone]
        distractor_clicks = [f for f in clicks if f.zone == ZoneType.distractor]

        zone_accuracy = len(correct_clicks) / len(clicks) if clicks else 0.0
        miss_rate = len(distractor_clicks) / len(clicks) if clicks else 0.0

        zone_counts = Counter(f.zone for f in frames)
        total = sum(zone_counts.values())
        entropy = 0.0
        if total > 1 and len(zone_counts) > 1:
            probs = [c / total for c in zone_counts.values()]
            raw_entropy = -sum(p * math.log2(p) for p in probs if p > 0)
            max_entropy = math.log2(len(ZoneType))
            entropy = raw_entropy / max_entropy if max_entropy > 0 else 0.0

        dwell_by_zone: dict[ZoneType, int] = {}
        for f in frames:
            dwell_by_zone[f.zone] = dwell_by_zone.get(f.zone, 0) + f.dwell_ms
        dominant_zone = (
            max(dwell_by_zone, key=lambda z: dwell_by_zone[z])
            if dwell_by_zone
            else ZoneType.idle
        )

        click_indices = [i for i, f in enumerate(frames) if f.event_type == ScreenEventType.click]
        zones_visited = 0
        if len(click_indices) >= 2:
            start, end = click_indices[-2], click_indices[-1]
            zones_visited = len({frames[i].zone for i in range(start, end + 1)})
        elif click_indices:
            zones_visited = len({f.zone for f in frames[: click_indices[-1] + 1]})

        click_latency_ms = 0
        if clicks:
            delta = (clicks[-1].t - frames[0].t).total_seconds()
            click_latency_ms = max(0, int(delta * 1000))

        return ScreenSample(
            session_id=session_id, t=now,
            zone_accuracy=zone_accuracy, miss_rate=miss_rate,
            cursor_entropy=min(1.0, entropy), dominant_zone=dominant_zone,
            zones_visited=zones_visited, click_latency_ms=click_latency_ms,
        )
