# Phase 3 — Local training on Apple Silicon

**Stack:** PyTorch + MPS (Metal) backend (primary), MLX if transformers support it.
**Serving:** Ollama (GGUF) or llama.cpp server behind `/v1/chat/completions` on localhost.
**Provider slot:** `selftrained` — wire via `LLM_SELFTRAINED_BASE_URL` env var (already in config).
**Fallback chain (unchanged):** free OpenRouter → Anthropic Claude on 429/error.

---

## OC-2 — Training pipeline

Fine-tune a small model (≤7B, e.g. Mistral-7B or Llama-3-8B) on EchoMind curriculum + intervention data.

- Use PyTorch with MPS backend (`mps` device) for Apple Silicon GPU acceleration.
- Fall back to MLX if the HuggingFace transformers `MPS` path has stability issues.
- Training data: EchoMind curriculum items + intervention response examples (existing DB schemas define the shapes).
- Output: local checkpoint file (`.pt` or HuggingFace `save_pretrained`).
- Deliverable: a `train.py` script that loads data, runs fine-tuning, and saves the checkpoint.

**Files owned:** `echomind/train/` (new directory).
**Do not touch:** `echomind/llm/`, `echomind/api/`, `echomind/agents/`, `echomind/graph/`.

## OC-3 — Serve checkpoint

Convert the saved checkpoint to GGUF format, serve via Ollama or llama.cpp, and wire into the provider router.

- Convert PyTorch checkpoint → GGUF (via `llama.cpp/convert.py` or Ollama import).
- Serve behind an OpenAI-compatible endpoint at `localhost` (e.g. `http://localhost:11434/v1/chat/completions` for Ollama, or `http://localhost:8080/v1/chat/completions` for llama.cpp server).
- Point `LLM_SELFTRAINED_BASE_URL` at the local endpoint.
- Integration test: send a request through `LLMRouter` with `provider="selftrained"` and verify a response.

**Note:** `selftrained` provider already exists as a placeholder in `echomind/llm/providers.py` — OC-3 fills in the real `base_url` wiring if needed.

**Files owned:** `echomind/llm/` (selftrained provider), infrastructure config / scripts for Ollama/llama.cpp setup.
**Do not touch:** `echomind/train/`, `echomind/agents/`, `echomind/graph/`.

## OC-4 — Provider routing tests + training smoke test + backend README

- Add unit/integration tests for the `selftrained` slot in `LLMRouter` (provider routing table respects `LLM_SELFTRAINED_BASE_URL`, fallback chain works when selftrained endpoint is down).
- Write a training smoke test (runs a single batch forward/backward pass on MPS device to verify the training stack is wired correctly — does NOT train to convergence).
- Write/update the backend README explaining the full system: what each provider does, how local training works, how to serve, and the fallback chain.

**Files owned:** `tests/llm/` (selftrained routing tests), `tests/train/` (smoke test), `README.md`.
**Do not touch:** `echomind/llm/` implementation, `echomind/train/` implementation, `echomind/api/`, `echomind/agents/`, `echomind/graph/`.

---

## Dependencies

| Step | Depends on | Deliverable |
|------|-----------|-------------|
| OC-2 | Phase 2 codebase | Training script + checkpoint |
| OC-3 | OC-2's checkpoint | Running local endpoint + integration test |
| OC-4 | OC-3's endpoint | Routing tests + smoke test + README |

OC-4 can begin smoke test in parallel with OC-2 (test only needs the training stack, not a trained checkpoint). Full routing tests wait on OC-3.

## Verification gate

`uv run pytest -m "not integration"` passes (no regressions). `LLMRouter` with `provider="selftrained"` returns a valid response from the local endpoint when running, and correctly falls back when not.
