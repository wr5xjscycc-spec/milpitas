# EchoMind

Adaptive early childhood learning platform — real-time sensor-driven engagement tracking with LLM-powered curriculum sequencing, intervention routing, and session summary generation.

## Architecture

Four LangGraph agent nodes orchestrated by `SessionRuntime`:

- **SensorAgent** — ingests signal frames (audio RMS, VAD), computes engagement baselines and rolling samples
- **InterventionAgent** — detects engagement dips (debounce / hard-floor), selects modality shifts, tracks recovery
- **CurriculumAgent** — selects and sequences concepts using Zone of Proximal Development (ZPD) graph traversal, grades submitted
- **MemoryAgent** — on session end, generates teacher summaries and parent updates via LLM, persists to Postgres

The LangGraph graph routes `START` → `curriculum_sequencing` (for initial/re-sequence) or `memory_processing` (for end-session). `SessionRuntime` provides the orchestration seam — it owns the tick loop, agent persistence via Redis, and modality-shift pub/sub.

## LLM Routing

| Priority | Provider | Trigger |
|----------|----------|---------|
| 1 | `selftrained` | `LLM_SELFTRAINED_BASE_URL` set + `llm_provider=selftrained` |
| 2 | OpenRouter (free tier) | Default — `openai/gpt-oss-120b:free` |
| 3 | Anthropic Claude | Model slug starts with `anthropic/` |

Fallback chain (when enabled): selftrained endpoint down → free OpenRouter → Anthropic Claude. Unreachable/error at each step cascades to the next.

## Local Training

1. Prepare a JSONL training dataset (each line: `{"messages": [...]}`)
2. Run training:
   ```bash
   uv run python -m echomind.train.train
   ```
3. Convert the saved checkpoint to GGUF and serve via Ollama:
   ```bash
   ollama create echomind-sft --model ./checkpoint.gguf
   ollama serve
   ```
4. Point the router at your local endpoint:
   ```bash
   export LLM_SELFTRAINED_BASE_URL=http://localhost:11434/v1
   ```
   Or set it in `.env`.

## Running Tests

```bash
# Offline suite (no external services required)
uv run pytest -m "not integration"

# Full suite (requires Postgres, Redis)
uv run pytest
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Health check |
| POST | `/sessions` | Create a new learning session |
| WS | `/sessions/{sid}/signals` | Ingest real-time signal frames |
| WS | `/sessions/{sid}/modality` | Subscribe to modality shift events |
| POST | `/sessions/{sid}/grade` | Submit a grade for the current concept |
| POST | `/sessions/{sid}/end` | End session and generate summaries |
| GET | `/sessions/{sid}/summary` | Retrieve session summaries |
| GET | `/children/{child_id}/profile` | Retrieve child profile |
