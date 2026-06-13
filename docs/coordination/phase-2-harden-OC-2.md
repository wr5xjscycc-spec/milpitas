# Phase 2 Harden — OC-2 brief: LLM provider/test fixes

You are OC-2. Debugging LLM code you did NOT write (writer≠debugger). Phases 0–2 merged.

**Two fixes, both in the LLM layer:**

1. **`AnthropicProvider` prefix bug.** When the routing slug is an OpenRouter-style
   `anthropic/claude-sonnet-4-6`, the DIRECT Anthropic SDK provider 404s ("model not found") because
   the Anthropic API expects a bare slug like `claude-sonnet-4-6`. Fix `echomind/llm/providers.py` so
   the `anthropic` (direct) provider strips a leading `anthropic/` from the model id before calling
   the SDK. (OpenRouter provider must keep the full slug.) Add a unit test in `tests/llm/` proving the
   strip (you may add `tests/llm/test_provider_prefix.py` — do NOT edit `tests/llm/test_router.py`,
   to avoid colliding with nothing here but keep it clean).

2. **`test_no_key_raises` is now invalid.** `.env` now has a real `ANTHROPIC_API_KEY` (and
   `OPENROUTER_API_KEY`), so the two `test_no_key_raises` tests (anthropic + openrouter) in
   `tests/llm/test_router.py` no longer raise. Rewrite them to `monkeypatch.delenv(...)` / pass an
   explicit empty key so they correctly assert the no-key error path REGARDLESS of `.env`. Keep them
   `@pytest.mark.integration` or move to default — your call, but they must PASS in whichever marker.

**Own ONLY:** `echomind/llm/providers.py`, `tests/llm/`. Do not touch other dirs.

**Verify:** `uv run pytest tests/llm -v` (run BOTH `-m "not integration"` and `-m integration` for
tests/llm) all green; `uv run pytest -m "not integration"` full suite still green (no regressions).
Commit ONLY your paths as `phase2-harden(OC-2): anthropic prefix strip + no-key tests`. Write
`/tmp/echomind-result-w654251f463dbfc-2-harden.md` ending with a line containing only `===DONE===`.
