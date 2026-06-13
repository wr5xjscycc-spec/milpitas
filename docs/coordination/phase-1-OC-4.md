# Phase 1 — OC-4 brief: Agent 4 (Memory + summaries)

You are OC-4. Phase 0 is merged (tag `phase-0`). `echomind.schemas`, `echomind.db`
(+ models `ChildProfileModel`, `SessionRecordModel`, `TeacherSummaryModel`, `ParentUpdateModel`,
`get_session()`, `redis_state.py`), `echomind.llm` router, and `echomind.data` all exist.

**Read first:** `docs/coordination/CONTRACT.md` (§1 schemas, §2 Redis keys, §3 LLM router, §4 db),
`project_overview.md` §3 (Agent 4 — Memory).

**Own ONLY:** `echomind/agents/agent4_memory.py` and `tests/agents/test_agent4*.py`.
Do NOT edit `echomind/agents/__init__.py`, schemas, db, llm, data. Import by full module path.

**Agent 4 — Memory (`MemoryAgent`):** runs ONCE at session end (not real-time).
- Read the full session from Redis via `redis_state`: `engagement`, `interventions`, `concept_log`,
  `grades`, plus `state` → assemble a `SessionRecord`.
- Compute the updated `ChildProfile`: modality preference weights (from intervention recovery
  outcomes), per-node `MasteryStatus` (from grade results), `avg_session_depth_s`, time-of-day pattern.
- Persist to DB via `get_session()`: upsert `child_profiles`, insert `session_records`
  (store the big log lists as JSONB), insert `teacher_summaries` + `parent_updates`.
- Generate via router with structured output:
  - `LLMRouter.complete(LLMTask.TEACHER_SUMMARY, …, response_model=TeacherSummary)` — plain language,
    ELOF-mapped (`elof_mappings`).
  - `LLMRouter.complete(LLMTask.PARENT_UPDATE, …, response_model=ParentUpdate)` — warmer, no jargon.
- NO direct Redis key strings — use the `redis_state` helper.

**Tests (`tests/agents/test_agent4_memory.py`):** `mock` LLM provider + `fakeredis` + SQLite (or a
db fixture) for persistence. Cover: SessionRecord assembly from seeded Redis logs, profile
computation (mastery transitions, modality weights), DB upsert/insert, summary generation via mock
(returns valid `TeacherSummary`/`ParentUpdate`). `pytest -m "not integration"` MUST pass offline.

**Finish:** `ruff format/check`, run `uv run pytest -m "not integration" tests/agents/test_agent4_memory.py`,
then commit ONLY your paths: `git add echomind/agents/agent4_memory.py tests/agents/test_agent4_memory.py && git commit -m "phase1(OC-4): memory agent + summaries"`.
Write `/tmp/echomind-result-w654251f463dbfc-4-p1.md` (summary, files, test cmd, PASS/FAIL tail)
ending with a line containing only `===DONE===`.
