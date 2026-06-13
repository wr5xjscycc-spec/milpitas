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

## Phase 0 — Foundation & Frozen Contract  ✅
*All 3 workers ran in parallel. Gate verified by orchestrator: `uv run pytest -m "not integration"`
→ **77 passed, 2 deselected**. Cross-module imports resolve. Tagged `phase-0`.*
- ✅ OC-2 — scaffold + 5 enums + 14 schemas + SQLAlchemy models + Alembic + redis_state helper + /health (46 tests)
- ✅ OC-3 — LLM provider router: openrouter/anthropic/selftrained/mock, env routing table (16 tests)
- ✅ OC-4 — 18-node concept graph + 42 Perseus items + ZPD lib (31 tests)

**Carry-forward into Phase 1:**
- FIX: config stale slug `gemini-2.0-flash-exp:free` → `meta-llama/llama-3.3-70b-instruct:free` (assign OC-2, owns config.py).
- HYGIENE: every worker uses scoped `git add <paths>`, never `git add -A` (OC-2's `-A` raced OC-3's files into its commit; harmless this time).
- `selftrained` base_url hardcoded → make env-configurable in Phase 3.

## Phase 1 — The Four Agents  ✅
*Gate verified by orchestrator: `uv run pytest -m "not integration"` → **144 passed, 2 deselected**.
Tagged `phase-1`. Gate caught a test-pollution bug the workers' self-reports missed (see below).*
- ✅ OC-2 — Agent 1 (Sensor) + Agent 2 (Intervention) [+ config slug fix]
- ✅ OC-3 — Agent 3 (Curriculum)
- ✅ OC-4 — Agent 4 (Memory + summaries)
- ✅ OC-3 hotfix — root-caused full-suite-only failure: test helper `_ts(delta)` ignored its arg →
  zero session duration → `avg_session_depth_s==0.0`. Fixed helper + hardened DB fixture isolation
  (assertion unchanged). Also committed `tests/agents/__init__.py` + final gpt-oss config slugs.

**Lesson:** worker "tests pass" ran files in isolation; the bug only appeared in the full suite.
Orchestrator full-suite gate is non-negotiable — confirmed its value here.

## Phase 2 — Orchestration + API  ✅
*Gate verified by orchestrator: `uv run pytest -m "not integration"` → **177 passed, 9 deselected**.
First integration assembly was GREEN (not red) — OC-4's full-session/demo-flow/cadence tests run
against OC-2's real SessionRuntime + pass. Tagged `phase-2`.*
- ✅ OC-2 — LangGraph graph (Agent 3 + Agent 4) + `SessionRuntime` (tick + rule-based Agent 2 outside graph); stateless-per-session, in-memory checkpointer (v1)
- ✅ OC-3 — FastAPI REST + WebSocket surface (calls only the 4 SessionRuntime methods)
- ✅ OC-4 — end-to-end integration tests (full session sim + demo flow + tick cadence)

**Carry-forward (all `@integration`, infra-gated — do NOT block gate; address when docker/AMD up):**
- `test_api_e2e.py` uses httpx `AsyncClient` in a way that TypeErrors → needs `ASGITransport(app=...)`
  fix so the API e2e tests are runnable once Postgres/Redis are up (no docker in this env).
- `test_no_key_raises` (anthropic) now invalid because real `ANTHROPIC_API_KEY` is set → rewrite to
  monkeypatch the key away.
- Real-infra validation (docker-compose Postgres+Redis + `-m integration`) pending — env has no docker.
- Deferred-fallback note: `AnthropicProvider` must strip the `anthropic/` OpenRouter-style prefix
  (or use bare `claude-*` slug) when used as the DIRECT provider — surfaced by the e2e run.

### Phase 2 — Hardening  ✅
- ✅ OC-2 — Anthropic prefix strip fix + no-key test rewrite
- ✅ OC-3 — API e2e tests runnable without docker (ASGITransport, runtime overrides, infra-free)
- ✅ OC-4 — PROGRESS.md update + Phase 3 local-training plan document

## Phase 3 — Local training on Apple Silicon  ⬜
- ⬜ OC-2 — training pipeline: fine-tune ≤7B model (Mistral-7B or Llama-3-8B) on EchoMind curriculum + intervention data. PyTorch + MPS (Metal) backend (or MLX if transformers support it). Save checkpoint locally.
- ⬜ OC-3 — serve trained checkpoint via Ollama (convert to GGUF) or llama.cpp server behind `/v1/chat/completions`. Point `LLM_SELFTRAINED_BASE_URL` at it. Integration test the endpoint.
- ⬜ OC-4 — provider-routing tests (selftrained slot in LLMRouter), training smoke test, backend README

**Fallback chain remains:** free OpenRouter → Anthropic Claude on 429/error.

---

## Decisions log
- LLM routing (FINAL, verified live 2026-06-13): free-first, Claude as fallback.
  - `CONCEPT_SEQUENCING` → `openai/gpt-oss-120b:free` (best free reasoning; clean JSON)
  - `INTERVENTION_DISAMBIGUATION` → `openai/gpt-oss-20b:free` (low-latency)
  - `TEACHER_SUMMARY`, `PARENT_UPDATE` → `openai/gpt-oss-120b:free` primary, **Anthropic Claude fallback**
  - Anthropic key is a FALLBACK only (used when a free model errors/rate-limits, e.g. 429). Stored in `.env`.
  - TODO (router enhancement, assign OC-3 post-Phase-1): add per-task **fallback chain** (primary free model → Anthropic Claude on error/429). Update config.py routing slugs to the gpt-oss values above.
  - `selftrained` provider = the AMD-trained model (Phase 3), served via vLLM-ROCm OpenAI-compatible endpoint; wire via `LLM_SELFTRAINED_BASE_URL` env.
- Scope: full backend incl. model setup. No frontend.
- Real-time 3s engagement tick lives **outside** the LangGraph step-graph (Redis shared state); LangGraph owns the deliberative agents.
- Phase 3 model training: local Mac (Apple Silicon MPS/MLX) NOT AMD cloud. (Overrides the previous AMD plan — the `selftrained` provider serve path via `LLM_SELFTRAINED_BASE_URL` is unchanged; only the compute target changed.)

## Phase gate history
- Phase 0 dispatched all 3 workers in parallel (user: "use all the agents"). Mitigation: strict
  per-dir ownership + scoped commits to avoid 3-writer collisions on shared files.
