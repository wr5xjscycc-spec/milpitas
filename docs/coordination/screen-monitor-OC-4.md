# Screen Monitor — OC-4 brief: Agent 1 fold + Agent 3 miss rate

You are OC-4. Execute Tasks 4 and 5 from the implementation plan at
`docs/superpowers/plans/2026-06-13-screen-monitor-gamification.md`.

**IMPORTANT — dependency check first:**
Before doing anything else, run:
```bash
python3 -c "from echomind.schemas.models import ZoneType, ScreenSample; print('schemas ready')"
```
If it prints "schemas ready", proceed. If it fails with ImportError, wait 30 seconds and try again.
OC-2 is adding these schemas now — they will be available shortly after their first commit.

**Read the plan first.** It has complete code for every step.

## Your tasks (in order):

### Task 4 — Update Agent 1 to fold zone_accuracy into engagement score
- Add `zone_accuracy: float | None = None` parameter to `_compute_score` in `echomind/agents/agent1_sensor.py`
- When `zone_accuracy` is not None, use weights: `0.35 vocal + 0.25 latency + 0.25 tap + 0.15 zone`
- When None, keep existing weights: `0.4 vocal + 0.3 latency + 0.3 tap`
- In the `tick` method, read `session:{session_id}:screen_latest` from Redis before calling `_compute_score`, parse as `ScreenSample`, pass `zone_accuracy`
  - Note: `self.redis` is a `RedisState` — access raw redis via `self.redis._redis`
  - Also need to pass `session_id` to `tick` — check the current signature first. If tick doesn't have session_id, read it from the frames: `session_id = tick_frames[-1].session_id`
- Add 2 tests to `tests/agents/test_agent1_sensor.py` (code in plan)
- Run `uv run pytest tests/agents/test_agent1_sensor.py -v` → all green
- Commit: `feat: agent1 folds zone_accuracy into engagement score`

### Task 5 — Update Agent 3 to skip concepts with high zone miss rate
- Add `check_zone_miss_rate(session_id)` method to `CurriculumAgent` in `echomind/agents/agent3_curriculum.py` (full code in plan)
  - Access raw Redis via `self.redis_state._redis`
  - Read last 2 entries from `session:{session_id}:zone_miss_log`
  - If both entries are for the current concept with miss_rate > 0.6 → call `_defer_and_resequence`
- Update `process_screen_frame` in `echomind/graph/runtime.py` to call `await curriculum.check_zone_miss_rate(session_id)` (full code in plan — check Task 5 Step 5)
  - Verify `CurriculumAgent` is already imported in runtime.py before adding import
- Add test `test_check_zone_miss_skips_concept_after_two_misses` to `tests/agents/test_agent3_curriculum.py`
- Run `uv run pytest tests/agents/test_agent3_curriculum.py -v` → all green
- Commit: `feat: agent3 skips concept on high zone miss rate from screen data`

## After both tasks:
- Run `uv run pytest -m "not integration" -q` → full suite green (no regressions)
- Write `/tmp/echomind-result-w654251f463dbfc-4-screen.md` ending with `===DONE===`
  Include: test count, methods added, any edge cases found.

Work in /Users/aarnavgutti/Documents/milpitas.
