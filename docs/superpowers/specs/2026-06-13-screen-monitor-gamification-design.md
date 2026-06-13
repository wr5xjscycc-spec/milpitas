# EchoMind — Screen Monitor & Gamification V3 Design

**Date:** 2026-06-13  
**Context:** Hackathon — prioritize demo impact over production hardening  
**Status:** Approved for implementation

---

## Overview

Add Agent 5 (ScreenMonitor) to the existing 4-agent EchoMind backend. The agent watches where the child moves their cursor and clicks during each learning activity, uses that data to adjust the session in real-time, and also captures short screen recording clips as training data for the local AI model.

---

## 1. Agent 5 — ScreenMonitor

### Role
Runs outside LangGraph, same pattern as Agent 1 and Agent 2. Receives raw mouse/click events from the browser via a new WebSocket endpoint, computes derived screen metrics, and publishes a `ScreenSample` to Redis for Agent 1 to fold into the engagement score.

### New WebSocket endpoint
```
WS /sessions/{sid}/screen
```
Receives `ScreenFrame` JSON every 500ms from the front-end client.

### ScreenFrame schema (new, `echomind/schemas/models.py`)
```python
class ZoneType(str, Enum):
    answer_zone    = "answer_zone"     # correct answer widget
    distractor     = "distractor"      # wrong options
    character      = "character"       # mascot / animated character
    navigation     = "navigation"      # back/next/skip buttons
    reward         = "reward"          # where stars/animations land
    idle           = "idle"            # blank / background

class ScreenEventType(str, Enum):
    click  = "click"
    dwell  = "dwell"   # cursor stationary >300ms in a zone
    move   = "move"    # zone transition

class ScreenFrame(BaseModel):
    session_id: str
    t: datetime
    zone: ZoneType
    event_type: ScreenEventType
    x_pct: float          # 0.0–1.0 normalized cursor x position
    y_pct: float          # 0.0–1.0 normalized cursor y position
    dwell_ms: int = 0     # ms spent in this zone (for dwell events)
    is_correct_zone: bool # front-end knows which zone holds the correct answer
```

### ScreenSample (output, `echomind/schemas/models.py`)
```python
class ScreenSample(BaseModel):
    session_id: str
    t: datetime
    zone_accuracy: float      # correct zone clicks / total clicks this window
    miss_rate: float          # clicks on distractors / total clicks
    cursor_entropy: float     # 0–1 measure of cursor wandering (high = confused/exploring)
    dominant_zone: ZoneType   # zone with most dwell time this window
    zones_visited: int        # distinct zones visited before last click
    click_latency_ms: int     # ms from first zone entry to click
```

### Agent 5 logic (`echomind/agents/agent5_screen.py`)
- Maintains a per-session window buffer (last 10 ScreenFrames) in Redis: `session:{sid}:screen_frames` LIST
- On each incoming ScreenFrame:
  1. Append to buffer, trim to last 10
  2. Compute ScreenSample from buffer
  3. Publish ScreenSample JSON to Redis pub/sub `session:{sid}:screen`
  4. Store latest ScreenSample in `session:{sid}:screen_latest` STRING
- `cursor_entropy` = normalized Shannon entropy over zone visit counts in the window
- `zones_visited` = distinct zones seen between the last two clicks
- Agent 5 also reads `session:{sid}:concept_queue` to get the current `concept_id`, and appends `{"concept_id": ..., "miss_rate": ...}` to `session:{sid}:zone_miss_log` whenever `miss_rate > 0.6` — so Agent 3 can identify exactly which concept the child is struggling with spatially

### Integration with Agent 1
`agent1_sensor.py` reads `session:{sid}:screen_latest` when computing the composite engagement score. Current formula (vocal + latency) becomes:

```
score = 0.45 * vocal_component + 0.35 * latency_component + 0.20 * zone_accuracy
```

If `session:{sid}:screen_latest` is absent (front-end hasn't sent screen frames yet), Agent 1 falls back to the existing 2-component formula with no change.

### Integration with Agent 3
Agent 3 (Curriculum) reads `session:{sid}:screen_latest` at concept selection time. If `miss_rate > 0.6` on the same concept for 2 consecutive questions, it skips that concept and re-queues it further down the ZPD, inserting a prerequisite concept first.

### Redis keys (new)
```
session:{sid}:screen_frames   LIST    last 10 ScreenFrame JSON strings
session:{sid}:screen_latest   STRING  latest ScreenSample JSON
session:{sid}:zone_miss_log   LIST    concept_ids where miss_rate > 0.6
```

---

## 2. Screen Recording Pipeline

### Front-end behaviour (spec for the front-end team)
- On session start: initialise `MediaRecorder` on the tab/window stream
- Record continuously in 10-second rolling segments (in-memory)
- On trigger event (intervention fired, combo earned, session end): finalise current segment and POST it
- Endpoint: `POST /sessions/{sid}/clips` with `multipart/form-data` body:
  - `clip`: binary webm/mp4 blob
  - `trigger`: string (intervention | combo | session_end)
  - `t`: ISO timestamp

### Backend clip endpoint (new, `echomind/api/app.py`)
```
POST /sessions/{sid}/clips
```
- Saves file to `data/clips/{session_id}/{timestamp}-{trigger}.webm`
- Writes metadata to Redis: `session:{sid}:clips` LIST → `{"path": "...", "trigger": "...", "t": "..."}`
- Returns `{"status": "ok", "path": "..."}`
- Directory created on first clip for a session

### Clip metadata in DB
`Agent 4 (Memory)` reads `session:{sid}:clips` at `end_session` and stores clip paths in `session_records` JSON field `screen_clips: list[str]`. Used as training data pointers for the local model fine-tuning pipeline.

---

## 3. New Gamification Stars (screen-driven)

Add to `StarType` enum in `echomind/schemas/gamification.py`:

| Star | Trigger | Value | Message |
|------|---------|-------|---------|
| `zone_ace` | First click lands in correct zone, `zones_visited == 1`, `click_latency_ms < 5000` | 20 pts | "🎯 Bullseye!" / "💥 Direct hit!" / "⚡ Laser focus!" |
| `cursor_explorer` | `zones_visited >= 4` before clicking (visited all zones = curious, thorough) | 15 pts | "🔭 Explorer!" / "🗺️ Map master!" / "🌍 Curious mind!" |
| `hot_streak_zone` | 3 consecutive questions with `zone_accuracy == 1.0` (zero misses) | 25 pts | "🔥 Zone master!" / "💫 Perfect aim!" / "🎯🎯🎯 Triple ace!" |

Add to `REWARD_MESSAGES` in `echomind/gamification/messages.py`.

Add to `GamificationEngine.on_screen_sample()` — new method called from SessionRuntime after each ScreenSample is published.

---

## 4. API Surface Changes

### New endpoints
```
WS   /sessions/{sid}/screen          receive ScreenFrame stream (Agent 5)
POST /sessions/{sid}/clips           upload screen recording clip
GET  /sessions/{sid}/screen/latest   latest ScreenSample (for debugging/dashboard)
```

### Auth
All three endpoints protected by `X-API-Key` (same as existing). WebSocket clips upload is HTTP so auth applies normally.

---

## 5. File Ownership (for agent dispatch)

| File | Owner |
|------|-------|
| `echomind/agents/agent5_screen.py` | OC-2 |
| `echomind/schemas/models.py` (ScreenFrame, ScreenSample, ZoneType, ScreenEventType) | OC-2 |
| `echomind/graph/runtime.py` (wire Agent 5 into start_session / ingest_signal) | OC-2 |
| `echomind/api/app.py` (WS /screen, POST /clips, GET /screen/latest) | OC-3 |
| `echomind/gamification/engine.py` (on_screen_sample, 3 new stars) | OC-3 |
| `echomind/schemas/gamification.py` (zone_ace, cursor_explorer, hot_streak_zone) | OC-3 |
| `echomind/agents/agent1_sensor.py` (fold zone_accuracy into score) | OC-4 |
| `echomind/agents/agent3_curriculum.py` (skip concept on high miss_rate) | OC-4 |
| `tests/agents/test_agent5_screen.py` | OC-4 |
| `tests/gamification/test_screen_stars.py` | OC-3 |

---

## 6. Hackathon Simplifications

- Agent 5 is in-process (not a separate service/container)
- Screen clips stored to local disk (`data/clips/`), not S3
- No video processing — clips are stored raw for later training use
- `cursor_entropy` uses a simple approximation (zone count distribution), not a full information-theoretic calculation
- Front-end zone detection is client-side (front-end tells backend which zone; no server-side computer vision)
- No auth on WS `/screen` endpoint (same as other WS endpoints)

---

## 7. Testing

All tests default suite (no `@integration`):

- `test_agent5_screen.py`: ScreenSample computed correctly from 10 ScreenFrames; cursor_entropy 0 when single zone; zone_accuracy correct
- `test_screen_stars.py`: zone_ace fired on first-click correct; cursor_explorer on 4+ zones; hot_streak_zone on 3 perfect windows
- `test_agent1_screen_integration.py`: engagement score uses zone_accuracy when screen_latest present; falls back gracefully when absent
- Clip upload endpoint: file saved to disk, metadata in Redis

---

## 8. Demo Script (hackathon judges)

1. Open session, show 5-agent architecture diagram
2. Move cursor around answer zones deliberately → cursor_explorer star fires
3. Click correct zone instantly → zone_ace fires → combo event if streak active
4. Deliberately click wrong zones 3× → Agent 3 skips concept, shows next in ZPD
5. Show Redis keys live: `session:{sid}:screen_latest` → real zone data
6. Show `data/clips/` folder → recording clip saved on combo event
