# Phase 1 — OC-2 brief: Agent 1 (Sensor) + Agent 2 (Intervention)

You are OC-2. Phase 0 is merged (tag `phase-0`); scaffold + `echomind.schemas` + `echomind.db`
(incl. `redis_state.py`) + `echomind.llm` router + `echomind.data` all exist and pass tests.

**Read first:** `docs/coordination/CONTRACT.md` (§1 schemas, §2 Redis keys, §3 LLM router),
`project_overview.md` §3 (Agents 1 & 2).

**Own ONLY:** `echomind/agents/agent1_sensor.py`, `echomind/agents/agent2_intervention.py`,
`tests/agents/` (your test files), and ONE small allowed edit to `echomind/config.py` (below).
You are the sole owner of `tests/agents/__init__.py` — create it (empty) so OC-3/OC-4's test files
have a package. Do NOT edit `echomind/agents/__init__.py` (import agents by full module path), schemas, db, llm, data.

**Config fix (you own config.py):** the routing default for `CONCEPT_SEQUENCING` and
`INTERVENTION_DISAMBIGUATION` references `gemini-2.0-flash-exp:free`, which no longer exists on
OpenRouter. Change it to `meta-llama/llama-3.3-70b-instruct:free`.

**Agent 1 — Sensor (`SensorAgent`):** consumes `SignalFrame`, emits `EngagementSample` every 3s.
- 90s baseline calibration phase (`is_baseline_phase=True`, set state `phase=baseline` then `active`).
- Engagement score 0..1 relative to baseline from vocal energy (RMS + `vad_speech_prob`),
  response latency (`prompt_shown_at`→`first_interaction_at`), and tap-tempo variance.
- Persist via `redis_state` helper: RPUSH `EngagementSample` to `session:{sid}:engagement`,
  update `session:{sid}:state` (score, baseline, phase). NO direct key strings, NO LLM.
- Design for testability: pure `ingest(frame)` + `tick(now)->EngagementSample`; no real timers/sleeps.

**Agent 2 — Intervention (`InterventionAgent`):** decides whether/how to shift; owns modality library.
- Triggers: debounce (score <0.35 for >6s → fire), hard floor (score <0.15 for 2s → immediate),
  cooldown ≥45s between interventions.
- 5 channels (`ModalityChannel`): rhythm_led, character_led, color_flood, quiet_reset, novelty_drop,
  with selection + within-session memory (don't repeat a channel that failed to recover this session).
- LLM via `LLMRouter.complete(LLMTask.INTERVENTION_DISAMBIGUATION, …)` ONLY when within-session
  history is ambiguous; otherwise rule-based.
- Output: publish `ModalityShift` to pub/sub `session:{sid}:modality`; RPUSH `InterventionRecord` to
  `session:{sid}:interventions`; track recovery (recovered within 30s, hold duration).

**Tests (`tests/agents/`):** use the `mock` LLM provider (`ECHOMIND_LLM_PROVIDER=mock`) and
`fakeredis`. Cover: baseline calibration, score computation edge cases, debounce vs hard-floor vs
cooldown, channel selection + no-repeat-failed, LLM fallback path (mock), recovery tracking.
`pytest -m "not integration"` MUST pass offline.

**Finish:** `ruff format/check`, run `uv run pytest -m "not integration" tests/agents`, then commit
ONLY your paths: `git add echomind/agents/agent1_sensor.py echomind/agents/agent2_intervention.py echomind/config.py tests/agents && git commit -m "phase1(OC-2): sensor + intervention agents"`.
Write `/tmp/echomind-result-w654251f463dbfc-2-p1.md` (summary, files, test cmd, PASS/FAIL tail)
ending with a line containing only `===DONE===`.
