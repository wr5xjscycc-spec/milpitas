# Phase 2 Harden — OC-3 brief: make API e2e tests runnable without docker

You are OC-3. You are fixing e2e TESTS written by OC-4 (writer≠debugger ✓). Phases 0–2 merged.

**Problem:** `tests/integration/test_api_e2e.py` (all `@pytest.mark.integration`) currently TypeErrors
and can't run — it uses httpx `AsyncClient` incorrectly and assumes real Postgres/Redis. Also
`tests/api/test_api.py::TestModalityWebSocket::test_modality_push` is integration-marked due to the
fakeredis async pub/sub trap.

**Goal:** make the FastAPI e2e path runnable in CI WITHOUT docker, by injecting test doubles through
the dependency-override hooks you already built (`get_runtime`, `get_db`):
1. Fix the httpx usage — use `httpx.ASGITransport(app=app)` with `AsyncClient(transport=..., base_url=...)`
   (or FastAPI `TestClient` for sync + its `websocket_connect`). Make the WS signal test work.
2. Override `get_runtime` with a REAL `SessionRuntime` constructed from **fakeredis + SQLite
   (in-memory, check_same_thread=False) + mock LLM provider**, and `get_db` with the same SQLite, so
   the full HTTP → runtime → graph → DB path runs with no external services.
3. Convert these from `@integration` to the DEFAULT suite (they no longer need infra). Keep ONE
   optional real-infra variant `@integration` if you like, but the default must validate the path.
4. For modality WS: assert delivery by publishing to the channel via the runtime's fakeredis and
   reading it through the WS, OR keep that single test `@integration`. No flaky hang in the default suite.

**Own ONLY:** `tests/integration/test_api_e2e.py`, `tests/api/test_api.py`, and (if needed for an
override hook) `echomind/api/app.py`. Do NOT edit graph, agents, schemas, db, llm, data.

**Verify:** `uv run pytest -m "not integration"` full suite green INCLUDING the now-default API e2e
tests; no hangs. Commit ONLY your paths as `phase2-harden(OC-3): API e2e runnable without infra`.
Write `/tmp/echomind-result-w654251f463dbfc-3-harden.md` ending with a line containing only `===DONE===`.
