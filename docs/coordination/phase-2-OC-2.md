# Phase 2 — OC-2 brief: LangGraph orchestration + SessionRuntime

You are OC-2. Phases 0–1 merged (tags `phase-0`, `phase-1`). All four agents + schemas + db +
redis_state + llm router + data exist and pass (144 tests).

**Read first:** `docs/coordination/phase-2-interface.md` (THE SEAM — authoritative), `CONTRACT.md`
(§2 Redis keys, §3 router), `project_overview.md` §6 (data flow).

**Own ONLY:** `echomind/graph/` (`graph.py`, `runtime.py`, state types) and `tests/graph/`.
Do NOT edit agents, schemas, db, llm, data, api. Import them by module path.

**Build:**
1. `echomind/graph/graph.py` — `build_graph(llm_router, redis, db_session_factory) -> CompiledGraph`
   wiring the DELIBERATIVE agents only: Agent 3 (curriculum sequencing — start + re-plan) and
   Agent 4 (session-end memory/summaries). **Do NOT add an Agent-2 LLM-disambiguation node — it is
   DEFERRED in v1 (see seam doc); Agent 2 is rule-based only in the runtime. No unreachable nodes.**
   Define a graph State (TypedDict or pydantic) carrying `session_id` + needed slices. Conditional
   edges per the data flow. Checkpointer: langgraph in-memory is acceptable for v1 (note it in the
   sentinel); Redis checkpointer is a nice-to-have.
2. `echomind/graph/runtime.py` — `SessionRuntime` with EXACTLY the 4 methods + constructor in the
   seam doc (`start_session`, `ingest_signal`, `submit_grade`, `end_session`), plus an injectable
   `clock`. The runtime runs Agent 1's tick + Agent 2's RULE-BASED logic in-process (no LLM, outside
   the graph), reads/writes Redis via `redis_state`, publishes `ModalityShift` to the pub/sub
   channel, and invokes the graph at the discrete decision points (start, re-plan, end).
3. The runtime is the ONLY thing the API (OC-3) and integration tests (OC-4) call — keep the 4
   method signatures stable.
4. **STATELESS PER SESSION:** `SessionRuntime` is a shared singleton across all sessions. Keep ALL
   per-session state in Redis keyed by `session_id` — NEVER on `self` (no `self.current_session`,
   no per-session caches). Concurrent sessions must not corrupt each other.

**Tests (`tests/graph/`):** fakeredis + SQLite + `mock` LLM provider + a deterministic injected
clock (NO real sleeps). Cover: graph compiles; `start_session` writes an initial ConceptQueue;
`ingest_signal` produces EngagementSamples and fires a ModalityShift on simulated disengagement;
`submit_grade` advances the queue; `end_session` returns a `TeacherSummary`+`ParentUpdate` and
persists rows. `pytest -m "not integration"` MUST pass offline.

**Finish:** `ruff format/check`, run `uv run pytest -m "not integration"` (FULL suite — your seam is
imported widely; make sure nothing regresses), then commit ONLY your paths
(`git add echomind/graph tests/graph`) with `phase2(OC-2): langgraph orchestration + SessionRuntime`.
Write `/tmp/echomind-result-w654251f463dbfc-2-p2.md` (summary, files, FULL-suite test cmd, PASS/FAIL
tail, checkpointer choice) ending with a line containing only `===DONE===`.
