# Phase 2 — Interface Seam (frozen for the phase)

Phase 2 has three tightly-coupled workers. They parallelize ONLY because this seam is fixed up
front. Build against these signatures exactly; if one is wrong, STOP and report in your sentinel.

## Architecture decision: what is INSIDE vs OUTSIDE the LangGraph graph
- **OUTSIDE the graph (real-time loop, `echomind/graph/runtime.py`):** Agent 1's 3-second tick and
  Agent 2's **rule-based** trigger/cooldown logic. These run per signal frame, read/write Redis
  shared-state, and publish `ModalityShift` to the `session:{sid}:modality` pub/sub channel. NO
  LLM, low latency. This is the `SessionRuntime`.
- **INSIDE the graph (`echomind/graph/graph.py`, deliberative, LLM-bearing):** Agent 3 (curriculum
  sequencing — session start + mid-session re-plan) and Agent 4 (session-end memory + summaries).
  The graph is INVOKED by the runtime at discrete decision points; it is not a per-frame loop.
- **DEFERRED in v1 (do NOT build this phase):** Agent 2's **LLM disambiguation** node. In v1 Agent 2
  is **rule-based only** in the real-time runtime (no LLM on the per-frame path — keeps latency low).
  Agent 2's LLM method exists from Phase 1 but is NOT invoked in the orchestrated flow yet. A future
  enhancement may add a fire-and-forget async graph invocation that publishes a *follow-up*
  ModalityShift; it is explicitly out of scope here so it isn't half-built. Do not add an unreachable
  node for it.
- The two halves communicate ONLY through the Redis shared-state keys in CONTRACT §2. The runtime
  triggers a graph invocation and then reads the graph's Redis writes (e.g. updated ConceptQueue).

## `echomind/graph/runtime.py` — `SessionRuntime` (built by OC-2, consumed by OC-3 & OC-4)
```python
class SessionRuntime:
    def __init__(self, redis, db_session_factory, llm_router, *, clock: Callable[[], datetime] = ...): ...

    async def start_session(self, child_id: str) -> str:
        "Create session_id, init Redis state (phase=baseline), invoke graph for initial ConceptQueue. Returns session_id."

    async def ingest_signal(self, session_id: str, frame: SignalFrame) -> EngagementSample | None:
        "Feed Agent 1; update Redis engagement+state; run Agent 2 rule logic; if it fires, publish ModalityShift + log InterventionRecord. Returns the EngagementSample for this tick (or None during sub-tick frames)."

    async def submit_grade(self, session_id: str, grade: GradeResult) -> None:
        "Append GradeResult to Redis; let Agent 3 advance/defer (may invoke graph for re-sequencing)."

    async def end_session(self, session_id: str) -> tuple[TeacherSummary, ParentUpdate]:
        "Set phase=ended; invoke Agent 4 graph node → assemble SessionRecord, persist profile+record+summaries to DB, return the two summaries."
```
- `clock` is injectable so tests use a deterministic clock (no real sleeps). Default = `lambda: datetime.now(UTC)`.
- The runtime owns graph invocation internally; OC-3/OC-4 never call the graph directly — only these 4 methods.
- **STATELESS PER SESSION:** the API injects ONE shared `SessionRuntime` singleton across all
  sessions. Therefore ALL per-session state lives in Redis (keyed by `session_id`) — NEVER on
  instance attributes (no `self.current_session`, no per-session caches on `self`). Concurrent
  sessions must not be able to corrupt each other.

## `echomind/graph/graph.py` — graph entrypoint (built by OC-2)
```python
def build_graph(llm_router, redis, db_session_factory) -> CompiledGraph: ...
# State = a TypedDict/pydantic state carrying session_id + the relevant Redis-backed slices.
# Checkpointer: langgraph Redis or in-memory (in-memory acceptable for v1; note it).
```

## API surface (built by OC-3, `echomind/api/`) — calls ONLY SessionRuntime
- `POST /sessions` body `{child_id}` → `{session_id}` (calls `start_session`)
- `WS /sessions/{sid}/signals` — client streams `SignalFrame` JSON → `ingest_signal`
- `WS /sessions/{sid}/modality` — server subscribes Redis `session:{sid}:modality`, pushes `ModalityShift` JSON
- `POST /sessions/{sid}/grade` body `GradeResult` → `submit_grade`
- `POST /sessions/{sid}/end` → `end_session` → `{teacher: TeacherSummary, parent: ParentUpdate}`
- `GET /sessions/{sid}/summary` → stored summaries from DB
- `GET /children/{child_id}/profile` → `ChildProfile` from DB
- Keep the existing `GET /health`. Use FastAPI dependency injection to provide a single shared
  `SessionRuntime` (constructed from `config.Settings` → redis, db, llm_router).

## Test seam (OC-4 integration)
- Each worker **constructs `SessionRuntime` DIRECTLY** in its own tests (fakeredis + SQLite + mock
  LLM + a controllable clock) using the Phase-1 fixture pattern. Do NOT add a shared
  `make_test_runtime` helper and do NOT edit `tests/conftest.py` (shared file — avoids ownership
  collisions). Keep test fixtures inside your own `tests/<dir>/`.
- OC-4 writes integration/e2e tests against `SessionRuntime` and the FastAPI app (TestClient +
  websocket test client). They will pass only after OC-2 & OC-3 land — that's expected; the
  orchestrator runs the full suite at the gate.
