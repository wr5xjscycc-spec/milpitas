# EchoMind Backend — FROZEN CONTRACT (v1)

**This document is authoritative.** Every worker implements code that matches these names,
shapes, and keys *exactly*. If something here is wrong or insufficient, STOP and report it in
your sentinel file — do **not** silently invent a different shape. Divergence here = a rewrite
at integration time.

Python package root: **`echomind/`**. Tests in **`tests/`**. Python 3.11+, managed with `uv`.

## 0. Package layout (who owns what)
```
echomind/
  config.py            # OC-2 — pydantic-settings, reads .env
  schemas/             # OC-2 — shared Pydantic I/O models (this doc, §1)
  db/                  # OC-2 — SQLAlchemy models + session + Alembic migrations (§4)
  llm/                 # OC-3 — provider router (§3)
  data/                # OC-4 — concept graph + perseus items + ZPD lib (§2 of spec)
  agents/              # Phase 1 — agent1_sensor, agent2_intervention, agent3_curriculum, agent4_memory
  graph/               # Phase 2 — LangGraph orchestration
  api/                 # Phase 2 — FastAPI app, routes, websockets
tests/                 # all workers add tests under here, namespaced by module
```
Each worker edits ONLY its assigned dirs in a given phase. `echomind/schemas/` and
`echomind/db/` are owned by OC-2 and frozen after Phase 0 — others import, never edit.

## 1. Shared Pydantic schemas (`echomind/schemas/`)
All models are `pydantic.BaseModel`. Timestamps are `datetime` (UTC, ISO-8601 on the wire).
Enums are `str, Enum`.

**Enums**
- `Domain`: `math` | `language_literacy` | `approaches_to_learning`
- `ModalityChannel`: `rhythm_led` | `character_led` | `color_flood` | `quiet_reset` | `novelty_drop`
- `InterventionTrigger`: `debounce` | `hard_floor`
- `GradeOutcome`: `correct` | `incorrect` | `skipped`
- `MasteryStatus`: `not_started` | `progressing` | `mastered` | `needs_revisit`

**`SignalFrame`** (raw input → Agent 1, from frontend)
`session_id: str`, `t: datetime`, `vocal_energy_rms: float`, `vad_speech_prob: float (0..1)`,
`touch_events: list[TouchEvent]`, `prompt_shown_at: datetime | None`, `first_interaction_at: datetime | None`
- `TouchEvent`: `ts: datetime`, `x: float | None`, `y: float | None`

**`EngagementSample`** (Agent 1 → shared state, every 3s)
`session_id: str`, `t: datetime`, `score: float (0..1)`, `baseline: float`,
`vocal_energy: float`, `response_latency_ms: float | None`, `tap_tempo_variance: float | None`,
`is_baseline_phase: bool`

**`ModalityShift`** (Agent 2 → WS push)
`session_id: str`, `t: datetime`, `channel: ModalityChannel`, `intensity: float (0..1)`,
`reason: str`, `triggered_by: InterventionTrigger`

**`InterventionRecord`** (Agent 2 log entry)
`session_id: str`, `t: datetime`, `channel: ModalityChannel`, `intensity: float`,
`triggered_by: InterventionTrigger`, `engagement_before: float`,
`recovered: bool | None`, `recovery_time_s: float | None`, `recovery_held_s: float | None`

**`ConceptNode`** (data, §2)
`id: str`, `domain: Domain`, `subdomain: str`, `label: str`,
`prerequisites: list[str]`, `indicators: list[str]`, `perseus_item_ids: list[str]`

**`GradeResult`** (Perseus → Agent 3)
`session_id: str`, `t: datetime`, `concept_id: str`, `item_id: str`,
`outcome: GradeOutcome`, `latency_ms: int | None`

**`ConceptQueue`** (Agent 3 → shared state)
`session_id: str`, `queue: list[str]` (concept_ids), `current: str | None`, `deferred: list[str]`

**`ConceptLogEntry`** (Agent 3 log entry)
`session_id: str`, `t: datetime`, `concept_id: str`, `item_id: str | None`,
`outcome: GradeOutcome | None`, `disengagement_flagged: bool`

**`ChildProfile`**
`child_id: str`, `modality_weights: dict[str, float]` (keys = ModalityChannel values),
`concept_mastery: dict[str, MasteryStatus]` (keys = concept_id),
`avg_session_depth_s: float`, `time_of_day_pattern: dict[str, float]`, `updated_at: datetime`

**`SessionRecord`** (assembled by Agent 4 at session end)
`session_id: str`, `child_id: str`, `started_at: datetime`, `ended_at: datetime`, `baseline: float`,
`engagement_timeseries: list[EngagementSample]`, `intervention_log: list[InterventionRecord]`,
`concept_log: list[ConceptLogEntry]`, `grade_results: list[GradeResult]`

**`ElofMapping`**: `domain: Domain`, `subdomain: str`, `status: MasteryStatus`
**`TeacherSummary`**: `session_id: str`, `child_id: str`, `text: str`, `elof_mappings: list[ElofMapping]`, `generated_at: datetime`
**`ParentUpdate`**: `session_id: str`, `child_id: str`, `text: str`, `generated_at: datetime`

## 2. Redis shared-state keys (the real-time bus — CRITICAL)
The 3s tick and intervention loop run OUTSIDE LangGraph and communicate via Redis. Keys are
namespaced per session. JSON values are the `.model_dump_json()` of the schema above.
- `session:{sid}:state`        — Redis HASH: fields `score`, `baseline`, `phase`
  (`baseline`|`active`|`ended`), `current_concept`, `last_intervention_t`, `cooldown_until`
- `session:{sid}:engagement`   — Redis LIST (RPUSH `EngagementSample` JSON)
- `session:{sid}:interventions`— Redis LIST (RPUSH `InterventionRecord` JSON)
- `session:{sid}:concept_log`  — Redis LIST (RPUSH `ConceptLogEntry` JSON)
- `session:{sid}:grades`       — Redis LIST (RPUSH `GradeResult` JSON)
- `session:{sid}:concept_queue`— Redis STRING (`ConceptQueue` JSON, overwritten)
- PUB/SUB channel `session:{sid}:modality` — publishes `ModalityShift` JSON (API layer subscribes → WS)
A thin `echomind/db/redis_state.py` helper (OC-2) wraps these keys with typed get/set/append
functions so no other module hand-writes key strings. **Use that helper.**

## 3. LLM provider router (`echomind/llm/`) — OC-3
Single entry point used by Agents 2/3/4:
```python
class LLMTask(str, Enum):
    INTERVENTION_DISAMBIGUATION = "intervention_disambiguation"
    CONCEPT_SEQUENCING = "concept_sequencing"
    TEACHER_SUMMARY = "teacher_summary"
    PARENT_UPDATE = "parent_update"

class LLMRouter:
    def complete(self, task: LLMTask, messages: list[dict],
                 response_model: type[BaseModel] | None = None,
                 tools: list | None = None) -> LLMResponse: ...
```
- `LLMResponse`: `text: str`, `parsed: BaseModel | None`, `provider: str`, `model: str`, `usage: dict`.
- Providers: `openrouter` (default; `OPENROUTER_API_KEY`), `anthropic` (direct, optional),
  `selftrained` (OpenAI-compatible base_url, for the AMD model — Phase 3), `mock` (deterministic, no network).
- Routing table in `config.py`, env-overridable. Defaults:
  - `TEACHER_SUMMARY`, `PARENT_UPDATE` → best Claude available via OpenRouter (e.g. `anthropic/claude-sonnet-4-6`)
  - `CONCEPT_SEQUENCING`, `INTERVENTION_DISAMBIGUATION` → a currently-available **free** OpenRouter model
- OC-3: query OpenRouter `/models` live to pick a valid free slug; make all slugs config-driven.
- `mock` provider MUST let every agent unit-test with NO key and NO network (deterministic outputs
  keyed by `LLMTask`). Set provider via `ECHOMIND_LLM_PROVIDER=mock` in tests.
- Structured output: when `response_model` is given, return `.parsed` as that validated model
  (use tool-use/JSON mode; mock returns a canned valid instance).

## 4. Database (`echomind/db/`) — OC-2
SQLAlchemy 2.0 (typed, `Mapped[...]`), async or sync (pick sync for simplicity), Alembic migrations.
Tables (mirror the persisted schemas): `child_profiles`, `session_records` (store the big
log lists as JSONB columns), `teacher_summaries`, `parent_updates`. `DATABASE_URL` from env.
Provide `get_session()` dependency + a `redis_state.py` helper (§2).

## 5. Config (`echomind/config.py`) — OC-2
`pydantic-settings` `Settings` reading `.env`: `openrouter_api_key`, `anthropic_api_key`,
`database_url`, `redis_url`, plus the LLM routing overrides. Import this everywhere; never read
`os.environ` directly elsewhere.

## 6. Testing baseline (ALL workers, every phase)
- `pytest` + `pytest-asyncio`. Tests live in `tests/<module>/`.
- Unit tests must run with NO external services and NO API key: use the `mock` LLM provider,
  fakeredis (or a redis fixture), and SQLite for DB unit tests where feasible.
- Integration tests that need Postgres/Redis are marked `@pytest.mark.integration` and rely on
  docker-compose. `pytest -m "not integration"` must pass with zero infra.
- Every public function/agent ships at least one happy-path + one edge-case test.

## 7. Conventions
- Format/lint: `ruff`. Type-check friendly. No secrets in code — read from `config.Settings`.
- Each worker, on finishing a phase, commits: `git add -A && git commit -m "phaseN(OC-x): <summary>"`.
- Sentinel on completion: write `/tmp/echomind-result-<pane>-pN.md` (summary + files + test cmd +
  test result) ending with a final line `===DONE===`.

**Contract version: v1 (frozen at Phase 0 start). Changes require orchestrator sign-off logged in PROGRESS.md.**
