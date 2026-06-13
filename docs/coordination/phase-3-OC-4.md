# Phase 3 — OC-4 brief: smoke test + selftrained routing tests + README

You are OC-4. Run in parallel with OC-2. You do NOT need OC-2's trained checkpoint — just the
training stack code (importable) for the smoke test. OC-3's selftrained endpoint is not up yet;
write those tests with a mock/stub so they pass offline.

## 1. Training smoke test — `tests/train/test_train_smoke.py`

Mark the full training run `@pytest.mark.integration`. The default-suite test only verifies:
- `echomind.train.config.TrainingConfig` is importable and has the expected fields
- `echomind.train.train` module is importable
- MPS is available (`torch.backends.mps.is_available()` — just assert no ImportError)
- The JSONL data file exists at the configured `data_path` and has ≥10 lines
- (Optional, `@integration`) A single forward pass through the LoRA model on a dummy input
  completes without error on MPS/CPU.

## 2. Selftrained provider routing tests — `tests/llm/test_selftrained.py`

Test the `selftrained` provider slot in `LLMRouter` **offline** (no real endpoint needed):
- When `LLM_SELFTRAINED_BASE_URL` is set, `LLMRouter` builds a `SelftrainedProvider` (or
  `OpenRouterProvider`-compatible pointing at that URL).
- When `LLM_SELFTRAINED_BASE_URL` is unset, `LLMRouter.complete(LLMTask.CONCEPT_SEQUENCING, ...)`
  falls back to the free OpenRouter model (mock the HTTP call — don't hit the network).
- When the selftrained endpoint returns a 503, the router falls back to Anthropic Claude
  (mock both calls; assert Anthropic is called second).

Read `echomind/llm/router.py` and `echomind/llm/providers.py` first to understand the current
routing logic before writing these tests. Only test what's actually wired — if fallback isn't
implemented yet, write the test as `@pytest.mark.integration` and skip with
`pytest.skip("fallback chain not yet wired")`.

## 3. README.md

Write/replace `README.md` in the project root with these sections (concise — no padding):
- **EchoMind Backend** — 2-sentence description
- **Architecture** — agent roles (1-2 lines each), LangGraph graph, SessionRuntime seam
- **LLM Routing** — provider priority table (selftrained → free OpenRouter → Anthropic fallback)
- **Local Training** — how to run `train.py`, how to serve via Ollama, how to set `LLM_SELFTRAINED_BASE_URL`
- **Running tests** — `uv run pytest -m "not integration"` (offline) vs full integration suite
- **API endpoints** — brief list of the 7 endpoints

## Finish

- `uv run pytest -m "not integration"` full suite green (≥186, no regressions)
- Commit ONLY `tests/train/`, `tests/llm/test_selftrained.py`, `README.md` as
  `phase3(OC-4): smoke test + selftrained routing tests + README`
- Write `/tmp/echomind-result-w654251f463dbfc-4-p3.md` ending with `===DONE===`
