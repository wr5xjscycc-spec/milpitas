# Screen Monitor — OC-2 brief: schemas + Agent 5 + runtime wiring

You are OC-2. Execute Tasks 1, 2, and 3 from the implementation plan at
`docs/superpowers/plans/2026-06-13-screen-monitor-gamification.md`.

**Read that plan first.** It has complete code for every step. Follow it exactly.

## Your tasks (in order):

### Task 1 — Add ScreenFrame + ScreenSample schemas
- Add `ZoneType`, `ScreenEventType`, `ScreenFrame`, `ScreenSample` to `echomind/schemas/models.py`
- Re-export from `echomind/schemas/__init__.py`
- Create `tests/schemas/test_screen_schemas.py` with the 3 tests from the plan
- Run `uv run pytest tests/schemas/test_screen_schemas.py -v` → 3 passed
- Commit: `feat: add ScreenFrame, ScreenSample, ZoneType schemas`

### Task 2 — Build Agent 5 (ScreenMonitorAgent)
- Create `echomind/agents/agent5_screen.py` (full code in plan)
- Create `tests/agents/test_agent5_screen.py` (6 tests in plan)
- Run `uv run pytest tests/agents/test_agent5_screen.py -v` → 6 passed
- Commit: `feat: add Agent 5 ScreenMonitorAgent`

### Task 3 — Wire Agent 5 into SessionRuntime
- Add `from echomind.agents.agent5_screen import ScreenMonitorAgent` to `runtime.py`
- Add `self._screen_monitor = ScreenMonitorAgent(redis)` in `__init__`
- Add `process_screen_frame` method (full code in plan)
- Run `uv run pytest tests/graph/ -v -m "not integration"` → all green
- Commit: `feat: wire Agent 5 into SessionRuntime`

## After all 3 tasks:
- Run `uv run pytest -m "not integration" -q` → full suite green
- Write `/tmp/echomind-result-w654251f463dbfc-2-screen.md` ending with `===DONE===`
  Include: test count, files created/modified, any issues.

Work in /Users/aarnavgutti/Documents/milpitas.
