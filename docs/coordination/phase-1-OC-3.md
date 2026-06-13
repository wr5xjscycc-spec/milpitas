# Phase 1 — OC-3 brief: Agent 3 (Curriculum)

You are OC-3. Phase 0 is merged (tag `phase-0`). `echomind.schemas`, `echomind.db`
(+ `redis_state.py`), `echomind.llm` router, and `echomind.data` (concept graph + ZPD lib) all exist.

**Read first:** `docs/coordination/CONTRACT.md` (§1 schemas, §2 Redis keys, §3 LLM router),
`project_overview.md` §3 (Agent 3 — Curriculum), and `echomind/data/concept_graph.py` (use its
`select_zpd`, `available_nodes`, `topological_order`, `prerequisites_met`).

**Own ONLY:** `echomind/agents/agent3_curriculum.py` and `tests/agents/test_agent3*.py`.
Do NOT edit `echomind/agents/__init__.py`, schemas, db, llm, data. Import by full module path.
Coordinate filenames with OC-2/OC-4 so test files don't collide (use the `_agent3` suffix).

**Agent 3 — Curriculum (`CurriculumAgent`):** decides *what concept* and *in what order*.
- Session start: read the child's profile (mastery map) — accept a `ChildProfile` (or load via a
  db repository function / mock in tests) → call `select_zpd` to pick 2–3 ZPD nodes → build a
  `ConceptQueue` and write it to `session:{sid}:concept_queue` via `redis_state`.
- During session: consume `GradeResult`s from `session:{sid}:grades` and disengagement signals
  (a flagged concept from Agent 2's activity / repeated incorrect+disengage) → advance to next
  queue item on mastery, or defer/re-approach a failing node. Append `ConceptLogEntry` to
  `session:{sid}:concept_log`.
- LLM via `LLMRouter.complete(LLMTask.CONCEPT_SEQUENCING, …)`: at session start for sequencing,
  and mid-session when a concept is failing (use `response_model` for a structured new queue).
- NO direct Redis key strings — use the `redis_state` helper.

**Tests (`tests/agents/test_agent3_curriculum.py`):** `mock` LLM provider + `fakeredis`. Cover:
ZPD selection at start, queue write, advance-on-mastery, defer-on-repeated-failure, grade intake
updating the log, LLM sequencing path (mock). `pytest -m "not integration"` MUST pass offline.

**Finish:** `ruff format/check`, run `uv run pytest -m "not integration" tests/agents/test_agent3_curriculum.py`,
then commit ONLY your paths: `git add echomind/agents/agent3_curriculum.py tests/agents/test_agent3_curriculum.py && git commit -m "phase1(OC-3): curriculum agent"`.
Write `/tmp/echomind-result-w654251f463dbfc-3-p1.md` (summary, files, test cmd, PASS/FAIL tail)
ending with a line containing only `===DONE===`.
