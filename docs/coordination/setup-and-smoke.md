# Setup & End-to-End Smoke Test

You are OC-2. Run everything yourself. Work in /Users/aarnavgutti/Documents/milpitas.

## What's already running
- Ollama: running at http://localhost:11434 (gemma4:e2b available)
- Postgres: running via brew services (postgresql@16)
- Redis: running via brew services
- FastAPI server: running at http://127.0.0.1:8000 (use 127.0.0.1, NOT localhost — node occupies localhost:8000)

## DB is already migrated. Do NOT re-run alembic.

## Your job: end-to-end smoke test of the live server

Run a full session flow against the live API at http://127.0.0.1:8000:

1. GET /health → assert {"status": "ok"}
2. POST /sessions {"child_id": "child-smoke-1"} → get session_id
3. POST /sessions/{sid}/grade with a valid GradeResult (check echomind/schemas/models.py for
   required fields — it needs `t` timestamp and `item_id` in addition to concept_id/outcome/etc.)
4. POST /sessions/{sid}/end → get teacher + parent summaries back
5. GET /children/child-smoke-1/profile → child profile
6. GET /children/child-smoke-1/game-state → stars, level, badges
7. GET /sessions/{sid}/rewards → reward events list

Print each response. If anything fails, read the relevant source file, fix the request (NOT the
source — just the test call), and retry. The app code is correct; adjust the request payloads.

Also send a few SignalFrame events over the WebSocket at ws://127.0.0.1:8000/sessions/{sid}/signals
using Python websockets or httpx. Check echomind/schemas/models.py for SignalFrame fields.

## After smoke test passes

Write a short summary of every response received, then:
- Write `/tmp/echomind-result-w654251f463dbfc-2-smoke.md` ending with `===DONE===`
  Include: all responses, any fixes needed to request payloads, confirmation everything is live.
