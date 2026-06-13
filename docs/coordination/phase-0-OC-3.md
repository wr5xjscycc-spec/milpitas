# Phase 0 — OC-3 brief: LLM provider router

You are OC-3. **WAIT until OC-2 has committed the scaffold** (orchestrator will tell you to start). Then `git pull`/refresh so `echomind/` and `pyproject.toml` exist.

**Read first:** `docs/coordination/CONTRACT.md` §3 (authoritative), `project_overview.md`.

**Deliverables (own `echomind/llm/` only):**
1. `LLMRouter`, `LLMTask`, `LLMResponse` exactly per CONTRACT §3.
2. Providers: `openrouter` (uses `config.Settings.openrouter_api_key`, OpenAI-compatible base `https://openrouter.ai/api/v1`, via the `openai` SDK or `httpx`), `anthropic` (direct, optional, skip gracefully if no key), `selftrained` (OpenAI-compatible `base_url` placeholder for the AMD model — Phase 3), and `mock` (deterministic, NO network, NO key).
3. Routing table in/agreeing with `config.py` (coordinate field names with OC-2's `Settings`; if you need a new setting, note it in your sentinel for OC-2 — do NOT edit `config.py`). Defaults per CONTRACT §3.
4. Pick a **currently-valid free OpenRouter model**: call `GET https://openrouter.ai/api/v1/models` and choose a `:free` slug that exists today; set it as the default for `CONCEPT_SEQUENCING`/`INTERVENTION_DISAMBIGUATION`. High-stakes tasks → best available Claude slug (e.g. `anthropic/claude-sonnet-4-6`). All slugs config-driven.
5. Structured output: when `response_model` is passed, return validated `.parsed`. `mock` returns a canned valid instance of the requested model.

**Tests (`tests/llm/`):** full coverage on the `mock` provider with NO key/network — `complete()` for every `LLMTask`, structured-output path, provider selection per task, graceful no-key behavior. `pytest -m "not integration"` MUST pass offline. Mark any real-network test `@pytest.mark.integration`. One optional integration test may hit OpenRouter with the real key behind the marker.

**On finish:** `ruff format/check`, run `uv run pytest -m "not integration" tests/llm`, then `git add -A && git commit -m "phase0(OC-3): LLM provider router"`. Write `/tmp/echomind-result-w654251f463dbfc-3-p0.md` (built / files / test cmd / PASS-FAIL tail / the free model slug you chose). End with a line containing only `===DONE===`.
