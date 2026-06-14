# Screen Monitor — OC-3 brief: API endpoints + gamification stars

You are OC-3. Execute Tasks 6 and 7 from the implementation plan at
`docs/superpowers/plans/2026-06-13-screen-monitor-gamification.md`.

**IMPORTANT — dependency check first:**
Before doing anything else, run:
```bash
python3 -c "from echomind.schemas.models import ZoneType; print('schemas ready')"
```
If it prints "schemas ready", proceed. If it fails with ImportError, wait 30 seconds and try again.
OC-2 is adding these schemas now — they will be available shortly after their first commit.

**Read the plan first.** It has complete code for every step.

## Your tasks (in order):

### Task 6 — New API endpoints
- Add `CLIPS_DIR` constant to `echomind/api/app.py`
- Add `WS /sessions/{sid}/screen` endpoint (receives ScreenFrame, calls runtime.process_screen_frame)
- Add `POST /sessions/{sid}/clips` endpoint (multipart upload, saves to data/clips/)
- Add `GET /sessions/{sid}/screen/latest` endpoint
- Add missing imports: `Form`, `UploadFile` from fastapi, `os`, `Path` from pathlib
- Add tests to `tests/api/test_api.py`: `test_screen_latest_returns_404_when_no_data` and `test_clips_upload_saves_file`
- Run `uv run pytest tests/api/test_api.py -v -m "not integration"` → all green
- Commit: `feat: add WS /screen, POST /clips, GET /screen/latest endpoints`

### Task 7 — Three new gamification stars
- Add `zone_ace`, `cursor_explorer`, `hot_streak_zone` to `StarType` in `echomind/schemas/gamification.py`
- Add messages for all 3 to `REWARD_MESSAGES` in `echomind/gamification/messages.py`
- Add `on_screen_sample()` method to `GamificationEngine` in `echomind/gamification/engine.py` (full code in plan)
- Create `tests/gamification/test_screen_stars.py` (6 tests in plan)
- Run `uv run pytest tests/gamification/test_screen_stars.py -v` → 6 passed
- Commit: `feat: zone_ace, cursor_explorer, hot_streak_zone gamification stars`

## After both tasks:
- Run `uv run pytest -m "not integration" -q` → full suite green (no regressions)
- Write `/tmp/echomind-result-w654251f463dbfc-3-screen.md` ending with `===DONE===`
  Include: test count, endpoints added, stars added.

Work in /Users/aarnavgutti/Documents/milpitas.
