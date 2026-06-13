# EchoMind Backend — Build Progress

**Orchestrator:** Claude (pane `…dbfc-1`) — coordinates only, writes no application code.
**Workers (opencode / DeepSeek V4 Flash):** OC-2 `…dbfc-2`, OC-3 `…dbfc-3`, OC-4 `…dbfc-4`.
**Spec:** `project_overview.md` (EchoMind, 4-agent LangGraph backend).
**Contract:** `docs/coordination/CONTRACT.md` (frozen — all workers cite it).

## How this works
- Each phase: dispatch workers in parallel → they write code **+ pytest tests** in their own dirs → write a sentinel `/tmp/echomind-result-<pane>-pN.md` ending `===DONE===` → commit their work to git.
- Orchestrator monitors via background `herdr agent wait`, **runs the test suite itself** (never trusts a DONE claim), commits coordination docs, tags the phase, then `/new`-clears all three workers before the next phase.
- writer ≠ debugger: fixes for a module go to a *different* worker than the author.

## Status legend
⬜ not started · 🟡 in progress · 🔵 verifying · ✅ done (tests green, committed)

---

## Phase 0 — Foundation & Frozen Contract  🟡
*All 3 workers running in parallel (per user request). Collision risk mitigated by strict dir
ownership + scoped commits: OC-3/OC-4 touch only their subdir and `git add` only their paths;
OC-2 alone owns root scaffold + schemas + db.*
- 🟡 OC-2 — project scaffold + shared schemas + SQLAlchemy models + migrations (implements CONTRACT.md)
- 🟡 OC-3 — LLM provider router (OpenRouter + Anthropic + self-trained slot + mock)
- 🟡 OC-4 — domain data: 18-node concept graph + 18 Perseus items + ZPD traversal lib

## Phase 1 — The Four Agents  ⬜
- ⬜ OC-2 — Agent 1 (Sensor) + Agent 2 (Intervention)
- ⬜ OC-3 — Agent 3 (Curriculum)
- ⬜ OC-4 — Agent 4 (Memory + summaries)

## Phase 2 — Orchestration + API  ⬜
- ⬜ OC-2 — LangGraph graph + session lifecycle (real-time tick outside the graph, via Redis)
- ⬜ OC-3 — FastAPI REST + WebSocket surface
- ⬜ OC-4 — end-to-end integration tests (full session sim + demo flow)

## Phase 3 — Custom model setup (AMD, $500 credits available)  ⬜
- ⬜ OC-2 — training pipeline (ROCm target, CPU fallback)
- ⬜ OC-3 — serve trained model behind OpenAI-compatible endpoint → register as router provider
- ⬜ OC-4 — provider-routing tests + training smoke test + backend README

---

## Decisions log
- LLM: provider router. High-stakes (teacher/parent summaries) → best Claude via OpenRouter; cheap reasoning → free OpenRouter model; self-trained slot reserved for the AMD model. Single OpenRouter key covers Claude + free models.
- Scope: full backend incl. model setup. No frontend.
- Real-time 3s engagement tick lives **outside** the LangGraph step-graph (Redis shared state); LangGraph owns the deliberative agents.

## Phase gate history
- Phase 0 dispatched all 3 workers in parallel (user: "use all the agents"). Mitigation: strict
  per-dir ownership + scoped commits to avoid 3-writer collisions on shared files.
