# Phase 2 Harden — OC-4 brief: PROGRESS.md update + Phase 3 local-training docs

You are OC-4. Independent harden task — no dependency on OC-2 or OC-3.

**Two things:**

1. **Update `PROGRESS.md`**:
   - In the Phase 2 harden status row set status to ✅ (it will be green once OC-2/OC-3 land).
   - In the Phase 3 section, replace all AMD/ROCm references with LOCAL TRAINING on Apple Silicon:
     - Training stack: PyTorch + MPS (metal) backend, or MLX if transformers support it.
     - Serving: Ollama or llama.cpp behind an OpenAI-compatible endpoint (localhost).
     - Provider: `selftrained` slot; wire via `LLM_SELFTRAINED_BASE_URL` env var (already in config).
     - Fallback chain remains: free OpenRouter → Anthropic Claude on 429/error.
   - Add a Decisions log entry: "Phase 3 model training: local Mac (Apple Silicon MPS/MLX) NOT AMD cloud."

2. **Write `docs/coordination/phase-3-plan.md`** — high-level plan for the three workers:
   - OC-2 owns: training pipeline — fine-tune a small model (≤7B, e.g. Mistral-7B or Llama-3-8B)
     on EchoMind curriculum + intervention data. PyTorch + MPS. Save checkpoint locally.
   - OC-3 owns: serve the checkpoint via Ollama (convert to GGUF) or llama.cpp server behind
     `/v1/chat/completions`. Point `LLM_SELFTRAINED_BASE_URL` at it. Integration test the endpoint.
   - OC-4 owns: provider routing tests (selftrained slot in LLMRouter), training smoke test,
     backend README explaining the full system.
   - Note: `selftrained` provider already exists as placeholder in `echomind/llm/providers.py`.

**Own ONLY:** `PROGRESS.md`, `docs/coordination/phase-3-plan.md`. Do NOT touch any echomind/ source.

**Finish:** commit as `phase2-harden(OC-4): progress update + phase3 local-training plan`.
Write `/tmp/echomind-result-w654251f463dbfc-4-harden.md` ending with `===DONE===`.
