# Phase 2 — OC-3 brief: FastAPI REST + WebSocket surface

You are OC-3. Phases 0–1 merged. Build the HTTP/WS surface that drives the system.

**Read first:** `docs/coordination/phase-2-interface.md` (THE SEAM — authoritative; you call ONLY
`SessionRuntime`'s 4 methods), `CONTRACT.md` (§1 schemas, §2 Redis), `project_overview.md` §4.

**Own ONLY:** `echomind/api/` (you MAY extend `app.py` but keep the existing `GET /health`) and
`tests/api/`. Do NOT edit graph, agents, schemas, db, llm, data.

**Build the endpoints exactly per the seam doc:**
- `POST /sessions {child_id}` → `{session_id}` (→ `start_session`)
- `WS /sessions/{sid}/signals` — receive `SignalFrame` JSON frames → `ingest_signal`
- `WS /sessions/{sid}/modality` — subscribe Redis pub/sub `session:{sid}:modality`, push `ModalityShift` JSON
- `POST /sessions/{sid}/grade` (`GradeResult`) → `submit_grade`
- `POST /sessions/{sid}/end` → `end_session` → `{teacher, parent}`
- `GET /sessions/{sid}/summary` → stored summaries (DB)
- `GET /children/{child_id}/profile` → `ChildProfile` (DB)
- Provide ONE shared `SessionRuntime` via FastAPI dependency injection, constructed from
  `config.Settings` (redis, db_session_factory, llm_router). Add a clean override hook so tests can
  inject a test runtime (fakeredis + SQLite + mock LLM).

**IMPORTANT — parallel build:** OC-2 is building `SessionRuntime` at the same time. Code against the
seam signatures. In YOUR tests, inject a stub/mock runtime (e.g. an object implementing the 4
methods) so `tests/api/` passes WITHOUT depending on OC-2's implementation landing first. Do not
import internals of the runtime — only its public methods per the seam.

**Tests (`tests/api/`):** FastAPI `TestClient` + websocket test client, with a mock/stub
`SessionRuntime` injected via the dependency override. Cover: POST /sessions, grade POST, end POST,
summary + profile GETs, signals-WS frame accepted.
- **Modality-WS testing — avoid the fakeredis async pub/sub trap:** a full WS round-trip that
  depends on fakeredis async pub/sub delivery often hangs/races. Either (a) assert the push path by
  subscribing to the channel directly after a runtime `publish` (not through the WS), OR (b) mark the
  full WS-round-trip test `@pytest.mark.integration`. Do NOT leave a flaky fakeredis-pubsub WS test
  in the default suite.
`pytest -m "not integration"` MUST pass offline (no hangs).

**Finish:** `ruff format/check`, run `uv run pytest -m "not integration"` (FULL suite), then commit
ONLY your paths (`git add echomind/api tests/api`) with `phase2(OC-3): FastAPI REST + WebSocket`.
Write `/tmp/echomind-result-w654251f463dbfc-3-p2.md` (summary, files, test cmd, PASS/FAIL tail)
ending with a line containing only `===DONE===`.
