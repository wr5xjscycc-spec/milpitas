# Screen Monitor & Gamification V3 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add Agent 5 (ScreenMonitor) that watches cursor/click zones in real-time and feeds data into the engagement scoring, curriculum sequencing, and gamification layers; plus a screen recording clip upload pipeline.

**Architecture:** Agent 5 runs in-process outside LangGraph (same pattern as Agent 1/2), receives `ScreenFrame` events over a new WebSocket, computes `ScreenSample` metrics, writes to Redis, and publishes to a pub/sub channel. Agent 1 reads the latest `ScreenSample` to fold `zone_accuracy` into its engagement score. Agent 3 reads `zone_miss_log` to skip concepts the child keeps missing. Three new gamification stars fire from screen data.

**Tech Stack:** FastAPI WebSocket, Redis pub/sub, Python `math`/`collections`, existing `fakeredis` test pattern, `multipart/form-data` for clip uploads.

---

## File Map

| Status | File | What changes |
|--------|------|-------------|
| CREATE | `echomind/agents/agent5_screen.py` | ScreenMonitorAgent — processes ScreenFrames → ScreenSamples |
| MODIFY | `echomind/schemas/models.py` | Add ZoneType, ScreenEventType, ScreenFrame, ScreenSample |
| MODIFY | `echomind/schemas/__init__.py` | Re-export new schema types |
| MODIFY | `echomind/agents/agent1_sensor.py` | Fold zone_accuracy into _compute_score |
| MODIFY | `echomind/agents/agent3_curriculum.py` | check_zone_miss_rate → skip concept on miss_rate > 0.6 |
| MODIFY | `echomind/graph/runtime.py` | Wire Agent 5 into start_session/ingest_signal |
| MODIFY | `echomind/api/app.py` | WS /screen, POST /clips, GET /screen/latest |
| MODIFY | `echomind/schemas/gamification.py` | Add zone_ace, cursor_explorer, hot_streak_zone to StarType |
| MODIFY | `echomind/gamification/engine.py` | Add on_screen_sample() method |
| MODIFY | `echomind/gamification/messages.py` | Add messages for 3 new star types |
| CREATE | `tests/agents/test_agent5_screen.py` | Agent 5 unit tests |
| CREATE | `tests/gamification/test_screen_stars.py` | Screen star gamification tests |
| MODIFY | `tests/agents/test_agent1_sensor.py` | Add screen integration tests |

---

## Task 1: Add ScreenFrame and ScreenSample schemas

**Files:**
- Modify: `echomind/schemas/models.py`
- Modify: `echomind/schemas/__init__.py`

- [ ] **Step 1: Write the failing import test**

Create `tests/schemas/test_screen_schemas.py`:

```python
def test_screen_frame_imports():
    from echomind.schemas.models import (
        ScreenEventType,
        ScreenFrame,
        ScreenSample,
        ZoneType,
    )
    assert ZoneType.answer_zone == "answer_zone"
    assert ScreenEventType.click == "click"

def test_screen_frame_validates():
    from datetime import datetime, timezone
    from echomind.schemas.models import ScreenEventType, ScreenFrame, ZoneType
    f = ScreenFrame(
        session_id="s1",
        t=datetime.now(timezone.utc),
        zone=ZoneType.answer_zone,
        event_type=ScreenEventType.click,
        x_pct=0.5,
        y_pct=0.3,
        is_correct_zone=True,
    )
    assert f.dwell_ms == 0

def test_screen_sample_validates():
    from datetime import datetime, timezone
    from echomind.schemas.models import ScreenSample, ZoneType
    s = ScreenSample(
        session_id="s1",
        t=datetime.now(timezone.utc),
        zone_accuracy=0.8,
        miss_rate=0.2,
        cursor_entropy=0.4,
        dominant_zone=ZoneType.answer_zone,
        zones_visited=3,
        click_latency_ms=1200,
    )
    assert s.zone_accuracy == 0.8
```

- [ ] **Step 2: Run to confirm failure**

```bash
uv run pytest tests/schemas/test_screen_schemas.py -v
```
Expected: `ImportError` — `ZoneType` not defined yet.

- [ ] **Step 3: Add enums and models to `echomind/schemas/models.py`**

Find the last enum definition in the file and add after it:

```python
class ZoneType(str, Enum):
    answer_zone = "answer_zone"
    distractor  = "distractor"
    character   = "character"
    navigation  = "navigation"
    reward      = "reward"
    idle        = "idle"


class ScreenEventType(str, Enum):
    click = "click"
    dwell = "dwell"
    move  = "move"
```

Then add these two Pydantic models near the other signal models (after `SignalFrame`):

```python
class ScreenFrame(BaseModel):
    session_id: str
    t: datetime
    zone: ZoneType
    event_type: ScreenEventType
    x_pct: float
    y_pct: float
    dwell_ms: int = 0
    is_correct_zone: bool


class ScreenSample(BaseModel):
    session_id: str
    t: datetime
    zone_accuracy: float
    miss_rate: float
    cursor_entropy: float
    dominant_zone: ZoneType
    zones_visited: int
    click_latency_ms: int
```

- [ ] **Step 4: Re-export from `echomind/schemas/__init__.py`**

Add to the existing imports in `echomind/schemas/__init__.py`:
```python
from echomind.schemas.models import (
    ...  # existing imports stay
    ScreenEventType,
    ScreenFrame,
    ScreenSample,
    ZoneType,
)
```

- [ ] **Step 5: Run tests**

```bash
uv run pytest tests/schemas/test_screen_schemas.py -v
```
Expected: 3 passed.

- [ ] **Step 6: Run full suite (no regressions)**

```bash
uv run pytest -m "not integration" -q
```
Expected: 229 passed (same count as before).

- [ ] **Step 7: Commit**

```bash
git add echomind/schemas/models.py echomind/schemas/__init__.py tests/schemas/test_screen_schemas.py
git commit -m "feat: add ScreenFrame, ScreenSample, ZoneType schemas"
```

---

## Task 2: Build Agent 5 — ScreenMonitorAgent

**Files:**
- Create: `echomind/agents/agent5_screen.py`
- Create: `tests/agents/test_agent5_screen.py`

- [ ] **Step 1: Write failing tests**

Create `tests/agents/test_agent5_screen.py`:

```python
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
```

- [ ] **Step 2: Run to confirm failure**

```bash
uv run pytest tests/agents/test_agent5_screen.py -v
```
Expected: `ImportError` — `agent5_screen` not found.

- [ ] **Step 3: Create `echomind/agents/agent5_screen.py`**

```python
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
```

- [ ] **Step 4: Run tests**

```bash
uv run pytest tests/agents/test_agent5_screen.py -v
```
Expected: 6 passed.

- [ ] **Step 5: Full suite check**

```bash
uv run pytest -m "not integration" -q
```
Expected: 232 passed (229 + 3 schema tests + 6 agent5 tests = 238 — adjust for actual count).

- [ ] **Step 6: Commit**

```bash
git add echomind/agents/agent5_screen.py tests/agents/test_agent5_screen.py
git commit -m "feat: add Agent 5 ScreenMonitorAgent"
```

---

## Task 3: Wire Agent 5 into SessionRuntime

**Files:**
- Modify: `echomind/graph/runtime.py`

- [ ] **Step 1: Add import and instantiation in `__init__`**

At the top of `runtime.py`, add the import:
```python
from echomind.agents.agent5_screen import ScreenMonitorAgent
```

In `SessionRuntime.__init__`, after `self._gamification = ...`, add:
```python
self._screen_monitor = ScreenMonitorAgent(redis)
```

- [ ] **Step 2: Add `process_screen_frame` method**

Add this method to `SessionRuntime`:

```python
async def process_screen_frame(self, session_id: str, frame: "ScreenFrame") -> "ScreenSample":
    from echomind.schemas.models import ScreenFrame, ScreenSample
    sample = await self._screen_monitor.process_frame(frame)
    raw_cid = await self._redis.get(f"session:{session_id}:child_id")
    if raw_cid is not None:
        child_id = raw_cid.decode() if isinstance(raw_cid, bytes) else raw_cid
        await self._gamification.on_screen_sample(session_id, child_id, sample)
    return sample
```

- [ ] **Step 3: Verify existing tests still pass**

```bash
uv run pytest tests/graph/ -v -m "not integration"
```
Expected: all green.

- [ ] **Step 4: Commit**

```bash
git add echomind/graph/runtime.py
git commit -m "feat: wire Agent 5 into SessionRuntime"
```

---

## Task 4: Update Agent 1 to fold zone_accuracy into engagement score

**Files:**
- Modify: `echomind/agents/agent1_sensor.py`

The current `_compute_score` signature is:
```python
def _compute_score(self, mean_rms, mean_vad, latency=None, tap_var=None) -> float:
```
It uses weights `0.4 vocal + 0.3 latency + 0.3 tap`. We need it to optionally accept `zone_accuracy` and rebalance to `0.35 vocal + 0.25 latency + 0.25 tap + 0.15 zone` when screen data is available.

- [ ] **Step 1: Write failing test**

Add to `tests/agents/test_agent1_sensor.py`:

```python
def test_score_with_zone_accuracy_increases_for_correct_zones():
    from echomind.agents.agent1_sensor import SensorAgent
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

def test_score_without_screen_data_unchanged():
    from echomind.agents.agent1_sensor import SensorAgent
    import fakeredis.aioredis
    from echomind.db.redis_state import RedisState
    redis = fakeredis.aioredis.FakeRedis()
    agent = SensorAgent(RedisState(redis))
    agent._baseline_complete = True
    agent._baseline_rms = [0.05]
    agent._baseline_vad = [0.5]
    score = agent._compute_score(0.05, 0.5, None, None, zone_accuracy=None)
    assert 0.0 <= score <= 1.0
```

- [ ] **Step 2: Run to confirm failure**

```bash
uv run pytest tests/agents/test_agent1_sensor.py::test_score_with_zone_accuracy_increases_for_correct_zones -v
```
Expected: `TypeError` — `_compute_score` doesn't accept `zone_accuracy`.

- [ ] **Step 3: Modify `_compute_score` in `agent1_sensor.py`**

Change the signature and body:

```python
def _compute_score(
    self,
    mean_rms: float,
    mean_vad: float,
    latency: tuple[float | None, float | None] | None = None,
    tap_var: tuple[float | None, float | None] | None = None,
    zone_accuracy: float | None = None,
) -> float:
    bl_rms = mean(self._baseline_rms) if self._baseline_rms else 0.1
    bl_vad = mean(self._baseline_vad) if self._baseline_vad else 0.1

    rms_ratio = min(mean_rms / max(bl_rms, 0.001), 1.0)
    vad_ratio = min(mean_vad / max(bl_vad, 0.001), 1.0)
    vocal_component = rms_ratio * 0.5 + vad_ratio * 0.5

    latency_component = 0.5
    if latency is not None and latency[0] is not None:
        latency_component = max(0.0, 1.0 - latency[0] / 10000.0)

    tap_component = 0.5
    if tap_var is not None and tap_var[0] is not None:
        tap_component = max(0.0, 1.0 - min(tap_var[0], 5.0) / 5.0)

    if zone_accuracy is not None:
        score = (
            0.35 * vocal_component
            + 0.25 * latency_component
            + 0.25 * tap_component
            + 0.15 * zone_accuracy
        )
    else:
        score = 0.4 * vocal_component + 0.3 * latency_component + 0.3 * tap_component

    return max(0.0, min(1.0, score))
```

Also update the `tick` method where `_compute_score` is called to pass `zone_accuracy`. In the `tick` method, before calling `_compute_score`, add:

```python
# read screen data if available
zone_accuracy: float | None = None
raw_screen = await self.redis._redis.get(f"session:{session_id}:screen_latest")
if raw_screen:
    from echomind.schemas.models import ScreenSample
    screen = ScreenSample.model_validate_json(raw_screen)
    zone_accuracy = screen.zone_accuracy
```

Then change the call:
```python
score = self._compute_score(mean_rms, mean_vad, latency, tap_var, zone_accuracy=zone_accuracy)
```

Note: `self.redis` is a `RedisState` object; access its underlying redis via `self.redis._redis`.

- [ ] **Step 4: Run tests**

```bash
uv run pytest tests/agents/test_agent1_sensor.py -v
```
Expected: all green including the 2 new tests.

- [ ] **Step 5: Full suite**

```bash
uv run pytest -m "not integration" -q
```
Expected: all green.

- [ ] **Step 6: Commit**

```bash
git add echomind/agents/agent1_sensor.py tests/agents/test_agent1_sensor.py
git commit -m "feat: agent1 folds zone_accuracy into engagement score"
```

---

## Task 5: Update Agent 3 to skip concepts with high zone miss rate

**Files:**
- Modify: `echomind/agents/agent3_curriculum.py`

- [ ] **Step 1: Write failing test**

Add to `tests/agents/test_agent3_curriculum.py` (create if doesn't exist):

```python
import json
import pytest
import fakeredis.aioredis
from echomind.agents.agent3_curriculum import CurriculumAgent
from echomind.db.redis_state import RedisState
from echomind.schemas.models import ConceptQueue


@pytest.mark.asyncio
async def test_check_zone_miss_skips_concept_after_two_misses():
    redis = fakeredis.aioredis.FakeRedis()
    rs = RedisState(redis)
    agent = CurriculumAgent(rs)

    queue = ConceptQueue(
        session_id="s1",
        queue=["counting_objects", "number_recognition"],
        current="counting_objects",
        deferred=[],
    )
    await rs.set_concept_queue("s1", queue)

    # push 2 miss log entries for counting_objects
    for _ in range(2):
        await redis.rpush(
            "session:s1:zone_miss_log",
            json.dumps({"concept_id": "counting_objects", "miss_rate": 0.8}),
        )

    updated = await agent.check_zone_miss_rate("s1")
    assert updated is not None
    assert updated.current != "counting_objects"
```

- [ ] **Step 2: Run to confirm failure**

```bash
uv run pytest tests/agents/test_agent3_curriculum.py::test_check_zone_miss_skips_concept_after_two_misses -v
```
Expected: `AttributeError` — `check_zone_miss_rate` not defined.

- [ ] **Step 3: Add `check_zone_miss_rate` to `CurriculumAgent`**

Add this method to `CurriculumAgent`:

```python
async def check_zone_miss_rate(self, session_id: str) -> ConceptQueue | None:
    """Skip current concept if zone miss rate > 0.6 for 2+ consecutive entries."""
    import json as _json
    raw_entries = await self.redis_state._redis.lrange(
        f"session:{session_id}:zone_miss_log", -2, -1
    )
    if len(raw_entries) < 2:
        return None

    queue = await self.redis_state.get_concept_queue(session_id)
    if queue is None or queue.current is None:
        return None

    entries = []
    for r in raw_entries:
        try:
            entries.append(_json.loads(r))
        except Exception:
            pass

    # check if last 2 entries are for the current concept with high miss rate
    same_concept_high_miss = all(
        e.get("concept_id") == queue.current and e.get("miss_rate", 0) > 0.6
        for e in entries
    )
    if same_concept_high_miss:
        return await self._defer_and_resequence(session_id, queue)

    return queue
```

Also add the import for `json` at the top of the file if not already present (it isn't).

Note: `self.redis_state` holds a `RedisState` instance. Access raw redis via `self.redis_state._redis`.

- [ ] **Step 4: Run tests**

```bash
uv run pytest tests/agents/test_agent3_curriculum.py -v
```
Expected: all green.

- [ ] **Step 5: Wire into SessionRuntime — call `check_zone_miss_rate` in `process_screen_frame`**

In `echomind/graph/runtime.py`, update `process_screen_frame` to also trigger Agent 3:

```python
async def process_screen_frame(self, session_id: str, frame: "ScreenFrame") -> "ScreenSample":
    from echomind.schemas.models import ScreenSample
    sample = await self._screen_monitor.process_frame(frame)

    raw_cid = await self._redis.get(f"session:{session_id}:child_id")
    if raw_cid is not None:
        child_id = raw_cid.decode() if isinstance(raw_cid, bytes) else raw_cid
        await self._gamification.on_screen_sample(session_id, child_id, sample)

    # let Agent 3 react to zone miss patterns
    rs = RedisState(self._redis)
    curriculum = CurriculumAgent(rs, self._llm_router)
    await curriculum.check_zone_miss_rate(session_id)

    return sample
```

Add missing imports at top of `runtime.py`:
```python
from echomind.agents.agent3_curriculum import CurriculumAgent
```
(It may already be imported — check before adding.)

- [ ] **Step 6: Full suite**

```bash
uv run pytest -m "not integration" -q
```
Expected: all green.

- [ ] **Step 7: Commit**

```bash
git add echomind/agents/agent3_curriculum.py echomind/graph/runtime.py tests/agents/test_agent3_curriculum.py
git commit -m "feat: agent3 skips concept on high zone miss rate from screen data"
```

---

## Task 6: Add new API endpoints (WS /screen, POST /clips, GET /screen/latest)

**Files:**
- Modify: `echomind/api/app.py`

- [ ] **Step 1: Write failing test**

Add to `tests/api/test_api.py`:

```python
def test_screen_latest_returns_404_when_no_data(client):
    # client fixture already exists in test_api.py — reuse it
    resp = client.get("/sessions/no-such-session/screen/latest")
    assert resp.status_code == 404

def test_clips_upload_saves_file(tmp_path, monkeypatch, client):
    import io
    # monkeypatch data/clips dir to tmp_path
    monkeypatch.setattr("echomind.api.app.CLIPS_DIR", str(tmp_path))
    resp = client.post(
        "/sessions/test-sid/clips",
        files={"clip": ("test.webm", io.BytesIO(b"fake-video-data"), "video/webm")},
        data={"trigger": "combo", "t": "2026-06-13T12:00:00Z"},
        headers={"X-API-Key": ""},
    )
    assert resp.status_code == 200
    assert "path" in resp.json()
```

- [ ] **Step 2: Run to confirm failure**

```bash
uv run pytest tests/api/test_api.py::test_screen_latest_returns_404_when_no_data -v
```
Expected: 404 not matched (route doesn't exist yet).

- [ ] **Step 3: Add the three endpoints and CLIPS_DIR to `echomind/api/app.py`**

Near the top of `app.py`, after existing imports, add:
```python
import os
from pathlib import Path

CLIPS_DIR = str(Path(__file__).parent.parent.parent / "data" / "clips")
```

Add these three endpoints after the existing `/sessions/{sid}/game/rewards` WS:

```python
@app.websocket("/sessions/{sid}/screen")
async def screen_ws(sid: str, websocket: WebSocket):
    from echomind.schemas.models import ScreenFrame
    runtime = await get_runtime()
    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_json()
            frame = ScreenFrame.model_validate(data)
            sample = await runtime.process_screen_frame(sid, frame)
            await websocket.send_json(sample.model_dump(mode="json"))
    except WebSocketDisconnect:
        pass


@app.post("/sessions/{sid}/clips", dependencies=[Depends(verify_api_key)])
async def upload_clip(
    sid: str,
    clip: UploadFile,
    trigger: str = Form("session_end"),
    t: str = Form(""),
    redis: Any = Depends(get_redis),
):
    import time
    ts = t or str(int(time.time()))
    safe_ts = ts.replace(":", "-").replace("T", "-")
    session_dir = Path(CLIPS_DIR) / sid
    session_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{safe_ts}-{trigger}.webm"
    path = session_dir / filename
    contents = await clip.read()
    path.write_bytes(contents)
    rel_path = str(Path("data") / "clips" / sid / filename)
    await redis.rpush(
        f"session:{sid}:clips",
        __import__("json").dumps({"path": rel_path, "trigger": trigger, "t": ts}),
    )
    return {"status": "ok", "path": rel_path}


@app.get("/sessions/{sid}/screen/latest", dependencies=[Depends(verify_api_key)])
async def get_screen_latest(sid: str, redis: Any = Depends(get_redis)):
    from echomind.schemas.models import ScreenSample
    raw = await redis.get(f"session:{sid}:screen_latest")
    if raw is None:
        raise HTTPException(status_code=404, detail="No screen data for session")
    return ScreenSample.model_validate_json(raw)
```

Also add the missing import at the top:
```python
from fastapi import Form, UploadFile
```

- [ ] **Step 4: Run tests**

```bash
uv run pytest tests/api/test_api.py -v -m "not integration"
```
Expected: all green including the 2 new tests.

- [ ] **Step 5: Full suite**

```bash
uv run pytest -m "not integration" -q
```
Expected: all green.

- [ ] **Step 6: Commit**

```bash
git add echomind/api/app.py tests/api/test_api.py
git commit -m "feat: add WS /screen, POST /clips, GET /screen/latest endpoints"
```

---

## Task 7: Add three screen-driven gamification stars

**Files:**
- Modify: `echomind/schemas/gamification.py`
- Modify: `echomind/gamification/engine.py`
- Modify: `echomind/gamification/messages.py`
- Create: `tests/gamification/test_screen_stars.py`

- [ ] **Step 1: Write failing tests**

Create `tests/gamification/test_screen_stars.py`:

```python
from datetime import datetime, timezone

import fakeredis.aioredis
import pytest

from echomind.gamification.engine import GamificationEngine
from echomind.schemas.models import ScreenSample, ZoneType


def _sample(zone_accuracy=1.0, miss_rate=0.0, zones_visited=1, click_latency_ms=1000, cursor_entropy=0.0):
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
    events = await engine.on_screen_sample("s1", "child1", _sample(
        zone_accuracy=1.0, zones_visited=1, click_latency_ms=2000
    ))
    types = [e.reward_type for e in events]
    from echomind.schemas.gamification import StarType
    assert StarType.zone_ace in types


@pytest.mark.asyncio
async def test_zone_ace_does_not_fire_when_wandering(redis):
    engine = GamificationEngine(redis)
    events = await engine.on_screen_sample("s1", "child1", _sample(
        zone_accuracy=1.0, zones_visited=5, click_latency_ms=2000
    ))
    from echomind.schemas.gamification import StarType
    types = [e.reward_type for e in events]
    assert StarType.zone_ace not in types


@pytest.mark.asyncio
async def test_cursor_explorer_fires_on_four_zones(redis):
    engine = GamificationEngine(redis)
    events = await engine.on_screen_sample("s1", "child1", _sample(
        zones_visited=4, zone_accuracy=0.5
    ))
    from echomind.schemas.gamification import StarType
    types = [e.reward_type for e in events]
    assert StarType.cursor_explorer in types


@pytest.mark.asyncio
async def test_hot_streak_zone_fires_after_three_perfect_windows(redis):
    engine = GamificationEngine(redis)
    from echomind.schemas.gamification import StarType
    all_events = []
    for _ in range(3):
        events = await engine.on_screen_sample("s1", "child1", _sample(zone_accuracy=1.0, zones_visited=1, click_latency_ms=1000))
        all_events.extend(events)
    types = [e.reward_type for e in all_events]
    assert StarType.hot_streak_zone in types


@pytest.mark.asyncio
async def test_hot_streak_zone_resets_on_bad_window(redis):
    engine = GamificationEngine(redis)
    from echomind.schemas.gamification import StarType
    await engine.on_screen_sample("s1", "child1", _sample(zone_accuracy=1.0, zones_visited=1))
    await engine.on_screen_sample("s1", "child1", _sample(zone_accuracy=1.0, zones_visited=1))
    # bad window — resets streak
    await engine.on_screen_sample("s1", "child1", _sample(zone_accuracy=0.3, zones_visited=1))
    # two more perfect — not enough for hat trick (streak was reset)
    events1 = await engine.on_screen_sample("s1", "child1", _sample(zone_accuracy=1.0, zones_visited=1))
    events2 = await engine.on_screen_sample("s1", "child1", _sample(zone_accuracy=1.0, zones_visited=1))
    types = [e.reward_type for e in events1 + events2]
    assert StarType.hot_streak_zone not in types


@pytest.mark.asyncio
async def test_reward_event_has_message(redis):
    engine = GamificationEngine(redis)
    events = await engine.on_screen_sample("s1", "child1", _sample(
        zone_accuracy=1.0, zones_visited=1, click_latency_ms=500
    ))
    assert any(e.message for e in events)
```

- [ ] **Step 2: Run to confirm failure**

```bash
uv run pytest tests/gamification/test_screen_stars.py -v
```
Expected: `AttributeError` — `StarType.zone_ace` not defined and `on_screen_sample` not defined.

- [ ] **Step 3: Add new star types to `echomind/schemas/gamification.py`**

Add to `StarType` enum:
```python
zone_ace        = "zone_ace"
cursor_explorer = "cursor_explorer"
hot_streak_zone = "hot_streak_zone"
```

- [ ] **Step 4: Add messages to `echomind/gamification/messages.py`**

Add to `REWARD_MESSAGES`:
```python
StarType.zone_ace:        ["🎯 Bullseye!", "💥 Direct hit!", "⚡ Laser focus!"],
StarType.cursor_explorer: ["🔭 Explorer!", "🗺️ Map master!", "🌍 Curious mind!"],
StarType.hot_streak_zone: ["🔥 Zone master!", "💫 Perfect aim!", "🎯🎯🎯 Triple ace!"],
```

- [ ] **Step 5: Add `on_screen_sample` to `echomind/gamification/engine.py`**

Add this method to `GamificationEngine`:

```python
async def on_screen_sample(
    self, session_id: str, child_id: str, sample: "ScreenSample"
) -> list["RewardEvent"]:
    from echomind.schemas.models import ScreenSample as _SS
    from echomind.schemas.gamification import StarType, RewardEvent
    from echomind.gamification.messages import get_reward_message
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc)
    events: list[RewardEvent] = []

    # zone_ace: first click was correct, no wandering, within 5s
    if (
        sample.zone_accuracy == 1.0
        and sample.zones_visited == 1
        and 0 < sample.click_latency_ms < 5000
    ):
        events.append(RewardEvent(
            session_id=session_id, child_id=child_id,
            reward_type=StarType.zone_ace, value=20, ts=now,
            message=get_reward_message(StarType.zone_ace),
        ))

    # cursor_explorer: visited 4+ zones before clicking
    if sample.zones_visited >= 4:
        events.append(RewardEvent(
            session_id=session_id, child_id=child_id,
            reward_type=StarType.cursor_explorer, value=15, ts=now,
            message=get_reward_message(StarType.cursor_explorer),
        ))

    # hot_streak_zone: 3 consecutive perfect windows
    streak_key = f"game:{session_id}:zone_ace_streak"
    if sample.zone_accuracy == 1.0:
        streak = await self._redis.incr(streak_key)
        if int(streak) >= 3:
            events.append(RewardEvent(
                session_id=session_id, child_id=child_id,
                reward_type=StarType.hot_streak_zone, value=25, ts=now,
                message=get_reward_message(StarType.hot_streak_zone),
            ))
            await self._redis.set(streak_key, 0)
    else:
        await self._redis.set(streak_key, 0)

    for event in events:
        await self._add_session_stars(session_id, child_id, event.value)
        await self._redis.rpush(f"session:{session_id}:rewards", event.model_dump_json())
        await self._redis.publish(f"game:{session_id}:rewards", event.model_dump_json())

    return events
```

Note: `self._redis` is the raw async Redis client (same as used in other engine methods).

- [ ] **Step 6: Run tests**

```bash
uv run pytest tests/gamification/test_screen_stars.py -v
```
Expected: 6 passed.

- [ ] **Step 7: Full suite**

```bash
uv run pytest -m "not integration" -q
```
Expected: all green.

- [ ] **Step 8: Commit**

```bash
git add echomind/schemas/gamification.py echomind/gamification/engine.py echomind/gamification/messages.py tests/gamification/test_screen_stars.py
git commit -m "feat: zone_ace, cursor_explorer, hot_streak_zone gamification stars"
```

---

## Task 8: Final verification and tag

- [ ] **Step 1: Run complete test suite**

```bash
uv run pytest -m "not integration" -v 2>&1 | tail -20
```
Expected: all green, count higher than 229.

- [ ] **Step 2: Restart the live server**

```bash
pkill -f "uvicorn echomind" 2>/dev/null; sleep 1
uv run uvicorn echomind.api.app:app --host 0.0.0.0 --port 8000 --reload &
sleep 3 && curl -s http://127.0.0.1:8000/health
```
Expected: `{"status":"ok"}`

- [ ] **Step 3: Quick smoke — screen endpoint exists**

```bash
curl -si http://127.0.0.1:8000/sessions/no-such/screen/latest -H "X-API-Key: echomind-dev-key-2026"
```
Expected: HTTP 404 with `{"detail":"No screen data for session"}`

- [ ] **Step 4: Tag**

```bash
git tag screen-monitor-v1
git log --oneline -6
```

- [ ] **Step 5: Commit plan doc**

```bash
git add docs/superpowers/plans/2026-06-13-screen-monitor-gamification.md
git commit -m "docs: screen monitor implementation plan"
```
