# Fix — Gamification wiring bug (OC-4)

You are OC-4. Debugging code you did NOT write (writer≠debugger ✓).

## Problem

After a live end-to-end smoke test, `GET /children/{child_id}/game-state` returned 0 stars
even after a correct grade was submitted. The `GamificationEngine` exists and its unit tests
pass, but `on_grade()` is not being triggered through the real session lifecycle.

## Your job

1. **Read** `echomind/graph/runtime.py` — find `submit_grade()` and trace whether it calls
   `self._gamification.on_grade(...)`. Also check `start_session` to see how `child_id` is
   stored (it's needed by `on_grade`).

2. **Read** `echomind/gamification/engine.py` — understand what `on_grade()` expects and what
   it writes to Redis.

3. **Reproduce** the bug:
   ```bash
   uv run pytest tests/gamification/ -v
   uv run pytest tests/integration/ -v -m "not integration"
   ```
   Look for any test that exercises the full `submit_grade → game state` path.

4. **Find the root cause** — likely one of:
   - `submit_grade` doesn't call `self._gamification.on_grade()` at all
   - `child_id` isn't available in `submit_grade` context (only `session_id` is passed)
   - `on_grade()` writes to Redis but `get_game_state()` reads from wrong key
   - `flush_session` zeroes out state before `get_game_state` is called
   - `concept_depth` lookup fails silently

5. **Fix the bug** in `echomind/graph/runtime.py` (and/or `echomind/gamification/engine.py`
   if needed). Do NOT rewrite — minimal targeted fix only.

6. **Add a regression test** in `tests/gamification/test_engine.py` (or a new file) that
   drives `submit_grade` through `SessionRuntime` with fakeredis and asserts `game-state.total_stars > 0`
   after a correct grade. This test must be in the default suite (no @integration).

7. **Verify**: `uv run pytest -m "not integration"` full suite green (213+ passed).

**Own ONLY:** `echomind/graph/runtime.py`, `echomind/gamification/engine.py` (if needed),
`tests/gamification/`. Do NOT touch API, schemas, agents, llm, data.

**Finish:** commit as `fix(OC-4): gamification on_grade wiring in SessionRuntime`.
Write `/tmp/echomind-result-w654251f463dbfc-4-fix-gami.md` ending with `===DONE===`.
Include: root cause found, fix applied, new test name, final test count.
