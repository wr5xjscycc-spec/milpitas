# Phase 3 — OC-3 brief: Gamification engine (rewards + focus mechanics)

You are OC-3. Independent task — no dependency on OC-2's checkpoint. Run now.

Build EchoMind's gamification layer: creative rewards for staying focused, completing concepts,
and maintaining engagement streaks. Target audience is early childhood (3–6 years), so rewards
are visual/audio cues surfaced via API events, not complex text.

---

## New schemas — `echomind/schemas/gamification.py`

```python
class StarType(str, Enum):
    focus    = "focus"      # engagement stayed high for 30s
    speed    = "speed"      # correct grade within 10s of concept delivery
    streak   = "streak"     # N consecutive correct grades
    brave    = "brave"      # attempted a hard concept (prerequisite depth ≥ 2)
    comeback = "comeback"   # correct grade after a prior incorrect on same concept

class RewardEvent(BaseModel):
    session_id: str
    child_id: str
    reward_type: StarType
    value: int               # points awarded (focus=10, speed=15, streak=20*n, brave=25, comeback=30)
    ts: datetime

class GameState(BaseModel):
    child_id: str
    total_stars: int         # lifetime cumulative
    session_stars: int       # this session only
    focus_streak: int        # consecutive 30s windows with engagement ≥ 0.6
    correct_streak: int      # consecutive correct grades
    level: int               # derived: total_stars // 100, capped at 10
    badges: list[str]        # earned badge slugs (see below)
    multiplier: float        # current score multiplier (1.0 base, up to 3.0)

class BadgeDefinition(BaseModel):
    slug: str
    name: str
    description: str
    threshold: int           # total_stars required
```

**Badges (hardcode these 8):**

| slug | name | description | threshold |
|------|------|-------------|-----------|
| `seedling` | Seedling | First 10 stars | 10 |
| `sprout` | Sprout | 50 stars earned | 50 |
| `explorer` | Explorer | 100 stars | 100 |
| `focus-ninja` | Focus Ninja | 5 consecutive focus windows | special |
| `streak-master` | Streak Master | 5 correct in a row | special |
| `brave-heart` | Brave Heart | Attempt 3 hard concepts | special |
| `comeback-kid` | Comeback Kid | 3 comebacks in one session | special |
| `champion` | Champion | Level 5 reached | special |

---

## Gamification engine — `echomind/gamification/engine.py`

```python
class GamificationEngine:
    def __init__(self, redis: AsyncRedis):
        self.redis = redis

    async def on_engagement_sample(self, session_id: str, child_id: str, sample: EngagementSample) -> list[RewardEvent]:
        """Called by SessionRuntime after each engagement sample. Returns any new reward events."""

    async def on_grade(self, session_id: str, child_id: str, grade: GradeResult, concept_depth: int) -> list[RewardEvent]:
        """Called after submit_grade. concept_depth = len(prerequisites) of the graded concept."""

    async def get_game_state(self, child_id: str, session_id: str | None = None) -> GameState:
        """Returns current game state for a child (lifetime + optional session overlay)."""

    async def flush_session(self, session_id: str, child_id: str) -> None:
        """Called at end_session — persists session_stars to lifetime total, resets session counters."""
```

**Multiplier rules (creative focus mechanic):**
- Base: `1.0x`
- Each consecutive focus window (engagement ≥ 0.6 for 30s): `+0.25x`, max `3.0x`
- Any engagement sample < 0.35: multiplier resets to `1.0x`
- All `value` in `RewardEvent` is BEFORE multiplier; `GameState.multiplier` is the current active multiplier
  (front-end applies it visually so kids see the meter fill up)

**Focus window tracking (Redis):**
- `game:{sid}:focus_windows` — INT, incremented each time a 30s focus window closes
- `game:{sid}:multiplier` — FLOAT string, reset on low engagement
- `game:{sid}:correct_streak` — INT, incremented on correct grade, reset on incorrect
- `game:{sid}:session_stars` — INT
- `game:{child_id}:total_stars` — INT (lifetime, persists across sessions)
- `game:{child_id}:badges` — SET of badge slugs earned
- `game:{child_id}:brave_count` — INT (hard concept attempts this session)
- `game:{child_id}:comeback_count:{sid}` — INT

A "focus window" closes when ≥ 6 consecutive EngagementSamples (at 3s tick = 18s of real time,
but use 10 samples as the threshold for playability) all have score ≥ 0.6.

---

## Wire into SessionRuntime — `echomind/graph/runtime.py`

OC-3 **MAY** edit `echomind/graph/runtime.py` to wire `GamificationEngine` in:
- After `_process_engagement_sample()` (or however Agent 1's result is stored), call
  `await self._gamification.on_engagement_sample(sid, child_id, sample)` and publish each
  `RewardEvent` to Redis pub/sub channel `game:{sid}:rewards`.
- After `submit_grade()`, call `await self._gamification.on_grade(sid, child_id, grade, depth)`.
  Get `concept_depth` from `load_concept_graph()` — count the node's prerequisites.
- In `end_session()`, call `await self._gamification.flush_session(sid, child_id)`.
- Inject `GamificationEngine` into `SessionRuntime.__init__` (optional kwarg, default to real impl).
- Also inject into `get_runtime()` dependency in `app.py`.

If wiring into runtime is too invasive, OC-3 may instead wire directly in the API layer (endpoints
call the engine) — use your judgment. Keep it clean.

---

## New API endpoints — `echomind/api/app.py`

```
GET  /children/{child_id}/game-state          → GameState
GET  /sessions/{sid}/rewards                  → list[RewardEvent] (from Redis game:{sid}:rewards list)
WS   /sessions/{sid}/rewards                  → stream RewardEvent JSON as they arrive (pub/sub game:{sid}:rewards)
```

The WS rewards stream is the key real-time hook — front-end subscribes and plays animations
(star burst, level-up, badge pop) as events arrive.

---

## Tests — `tests/gamification/`

Write tests (fakeredis, no network):
- `test_focus_window` — 10 high-score samples → focus star emitted, multiplier increases
- `test_multiplier_reset` — high × 9, low × 1, high × 10 → multiplier reset, new focus star
- `test_correct_streak` — 5 correct grades → streak star at grade 5, value = 20×5
- `test_brave_star` — grade on concept with depth ≥ 2 → brave star
- `test_comeback` — incorrect then correct on same concept → comeback star
- `test_badge_unlock` — total_stars crossing threshold → badge slug appears in GameState
- `test_flush_session` — flush adds session_stars to lifetime total_stars
- `test_get_game_state` — returns correct multiplier + level (total_stars // 100)
- `test_api_game_state` — GET /children/{id}/game-state via TestClient returns 200 + GameState JSON

All default suite (no @integration). Use `app.dependency_overrides` for engine injection if needed.

---

## Finish

- `ruff format echomind/gamification/ tests/gamification/`
- `uv run pytest -m "not integration"` full suite green (≥186 + new gamification tests)
- Commit ONLY `echomind/gamification/`, `echomind/schemas/gamification.py`,
  `echomind/graph/runtime.py` (if wired there), `echomind/api/app.py`, `tests/gamification/`
  as `phase3(OC-3): gamification engine — focus multiplier, stars, badges`
- Write `/tmp/echomind-result-w654251f463dbfc-3-p3.md` ending with `===DONE===`
  Include: test count, badge list, any wiring decisions made.
