# Phase 3 — OC-3 brief: Wire selftrained provider to local Ollama

You are OC-3. OC-2's training pipeline is done. Wire the `selftrained` LLM slot to the Ollama
instance already running on this Mac.

## What's available locally

- **Ollama** is running at `http://localhost:11434`
- **`gemma4:e2b`** (5.1B, Q4_K_M) is already pulled — use this as the `selftrained` model
- **TinyLlama LoRA checkpoint** at `checkpoints/tinyllama-lora/` (adapter_model.safetensors)
  — leave this for future use; no need to convert now

## Task: wire `selftrained` provider

### 1. `echomind/llm/providers.py` — fill in `SelftrainedProvider`

The `SelftrainedProvider` placeholder already exists. Make it a real OpenAI-compatible client
pointing at `LLM_SELFTRAINED_BASE_URL`:

```python
class SelftrainedProvider(LLMProvider):
    def __init__(self, base_url: str, model: str):
        # base_url e.g. "http://localhost:11434/v1"
        # model e.g. "gemma4:e2b"
        self._client = openai.AsyncOpenAI(base_url=base_url, api_key="ollama")
        self._model = model

    async def complete(self, task, messages, response_model=None, tools=None) -> LLMResponse:
        # call self._client.chat.completions.create(model=self._model, messages=messages)
        # same pattern as OpenRouterProvider
        ...
```

### 2. `echomind/config.py` — add two settings

```python
llm_selftrained_base_url: str = "http://localhost:11434/v1"
llm_selftrained_model: str = "gemma4:e2b"
```

(Env vars: `LLM_SELFTRAINED_BASE_URL`, `LLM_SELFTRAINED_MODEL`)

### 3. `echomind/llm/router.py` — activate the selftrained slot

In `LLMRouter.__init__`, when `settings.llm_selftrained_base_url` is set, build
`SelftrainedProvider` and register it. A task routed to `"selftrained"` should use it.
Add a fallback: if a `selftrained` call raises `httpx.ConnectError` (Ollama not running), catch
it and retry with the configured free OpenRouter model for that task.

### 4. `.env.example` — document the new vars

```
LLM_SELFTRAINED_BASE_URL=http://localhost:11434/v1
LLM_SELFTRAINED_MODEL=gemma4:e2b
```

### 5. Quick smoke — run in terminal to prove the wiring works

```bash
python -c "
import asyncio, os
os.environ['LLM_SELFTRAINED_BASE_URL'] = 'http://localhost:11434/v1'
os.environ['LLM_SELFTRAINED_MODEL'] = 'gemma4:e2b'
from echomind.llm.providers import SelftrainedProvider
from echomind.schemas.models import LLMTask
async def main():
    p = SelftrainedProvider('http://localhost:11434/v1', 'gemma4:e2b')
    r = await p.complete(LLMTask.TEACHER_SUMMARY, [{'role':'user','content':'Say hello in 5 words.'}])
    print('OK:', r.content[:80])
asyncio.run(main())
"
```

Include the output in your sentinel.

## Own ONLY

`echomind/llm/providers.py`, `echomind/llm/router.py`, `echomind/config.py`, `.env.example`
Do NOT touch `echomind/train/`, `echomind/gamification/`, `echomind/agents/`, `echomind/graph/`.

## Finish

- `uv run pytest -m "not integration"` full suite still green (213+, no regressions)
- Commit ONLY your paths as `phase3(OC-3): wire selftrained provider to local Ollama (gemma4:e2b)`
- Write `/tmp/echomind-result-w654251f463dbfc-3-p3-serving.md` ending with `===DONE===`
  Include: smoke test output, any fallback wiring notes.
