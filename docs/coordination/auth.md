# Feature — API Key Authentication (OC-2)

You are OC-2. Add lightweight API key auth to the EchoMind FastAPI backend.

## Approach: static API key in header

MVP auth — no user DB needed. Callers pass `X-API-Key: <key>` header. The key is set via
`ECHOMIND_API_KEY` env var (in `.env`). If the header is missing or wrong → 401.

## What to build

### 1. `echomind/config.py`
Add:
```python
echomind_api_key: str = ""   # empty = auth disabled (dev mode)
```

### 2. `echomind/api/auth.py` (new file)
```python
from fastapi import Header, HTTPException, Security
from fastapi.security import APIKeyHeader

api_key_scheme = APIKeyHeader(name="X-API-Key", auto_error=False)

async def verify_api_key(api_key: str | None = Security(api_key_scheme)) -> None:
    """FastAPI dependency. If ECHOMIND_API_KEY is set, enforce it. If empty, allow all (dev mode)."""
    from echomind.config import Settings
    settings = Settings()
    if not settings.echomind_api_key:
        return   # dev mode — no key required
    if api_key != settings.echomind_api_key:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")
```

### 3. `echomind/api/app.py` — add dependency to all non-health endpoints

Import `verify_api_key` and add `Depends(verify_api_key)` to every endpoint EXCEPT `GET /health`.
Pattern:
```python
@app.post("/sessions", dependencies=[Depends(verify_api_key)])
async def create_session(...):
```

Do this for all 6 non-health routes (POST /sessions, WS signals, WS modality, POST grade,
POST end, GET summary, GET profile, GET game-state, GET rewards, WS game/rewards).

### 4. `.env` — add key
Add to the real `.env` file:
```
ECHOMIND_API_KEY=echomind-dev-key-2026
```
Add to `.env.example`:
```
ECHOMIND_API_KEY=your-secret-key-here
```

### 5. Tests — `tests/api/test_auth.py`
- `test_health_no_key` — GET /health without key → 200 (health is always public)
- `test_protected_no_key` — POST /sessions without key when key is set → 401
- `test_protected_wrong_key` — POST /sessions with wrong key → 401
- `test_protected_correct_key` — POST /sessions with correct key → 200
- `test_dev_mode_no_key` — when `ECHOMIND_API_KEY=""`, POST /sessions without key → 200

Use `app.dependency_overrides` to inject a Settings with `echomind_api_key="test-key"` for
the "key is set" tests. No real .env reading in tests.

### 6. CORS — while you're in app.py

Add CORS middleware so a frontend can connect:
```python
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],    # tighten in production
    allow_methods=["*"],
    allow_headers=["*"],
)
```

## Own ONLY
`echomind/api/auth.py` (new), `echomind/api/app.py`, `echomind/config.py`, `.env`,
`.env.example`, `tests/api/test_auth.py` (new).
Do NOT touch graph, agents, schemas, db, llm, data, gamification.

## Finish
- `uv run pytest -m "not integration"` full suite green (213+ passed + new auth tests)
- Restart the live server: `pkill -f "uvicorn echomind"` then
  `uv run uvicorn echomind.api.app:app --host 0.0.0.0 --port 8000 --reload &`
- Verify: `curl -s http://127.0.0.1:8000/health` → 200, 
  `curl -s -X POST http://127.0.0.1:8000/sessions -H "Content-Type: application/json" -d '{"child_id":"x"}'` → 401,
  same with `-H "X-API-Key: echomind-dev-key-2026"` → 200
- Commit as `feat(OC-2): API key auth + CORS`
- Write `/tmp/echomind-result-w654251f463dbfc-2-auth.md` ending with `===DONE===`
