# Phase 2 — OC-4 brief: end-to-end integration tests + demo flow

You are OC-4. Phases 0–1 merged. You write the integration/e2e tests that prove the whole backend
works together — the verification the orchestrator relies on at the gate.

**Read first:** `docs/coordination/phase-2-interface.md` (THE SEAM), `CONTRACT.md`,
`project_overview.md` §6 (data flow) and §8 (the 5-minute demo flow for judges).

**Own ONLY:** `tests/integration/` (and `tests/e2e/` if you prefer). Do NOT edit any `echomind/`
source. If a test reveals a real source bug, REPORT it in your sentinel (do not fix others' code).

**Build:**
1. `tests/integration/test_full_session.py` — drive a full session through `SessionRuntime`
   (fakeredis + SQLite + mock LLM + deterministic clock): `start_session` → baseline frames →
   active play frames → simulate disengagement (low vocal/long-latency frames) → assert a
   `ModalityShift` is published (this is Agent 2 **rule-based** — Agent 2's LLM disambiguation is
   DEFERRED in v1, so do NOT assert any LLM-driven intervention) → `submit_grade` (correct +
   incorrect) → assert ConceptQueue advances/defers → `end_session` → assert
   `TeacherSummary`+`ParentUpdate` returned AND `child_profiles`/`session_records`/summary rows persisted.
2. `tests/integration/test_demo_flow.py` — encode the judges' 5-minute demo (project_overview §8,
   steps 1–7) as one scripted assertion sequence.
3. `tests/integration/test_api_e2e.py` — through the FastAPI app (TestClient + ws client) with the
   real `SessionRuntime` wired: POST /sessions → ws signals → ws modality receives shift → grade →
   end → GET summary/profile.
4. A 3s-tick cadence test using the injected clock (NO real sleeps): N frames over simulated time
   produce the expected number of `EngagementSample`s.

**IMPORTANT — parallel build:** OC-2 (`SessionRuntime`/graph) and OC-3 (API) are being built at the
same time. Write these tests against the seam signatures now. They may not pass until OC-2 & OC-3
land — that is expected and fine; the orchestrator runs the full suite at the gate. Mark anything
needing real Postgres/Redis with `@pytest.mark.integration`; the default (fakeredis + SQLite + mock
LLM) variants must be collectible and run under `pytest -m "not integration"`.

**Finish:** `ruff format/check`, then commit ONLY your paths (`git add tests/integration`) with
`phase2(OC-4): integration + demo-flow tests`. Write `/tmp/echomind-result-w654251f463dbfc-4-p2.md`
(summary, files, what passes now vs pending OC-2/OC-3, any source bugs found) ending with a line
containing only `===DONE===`.
