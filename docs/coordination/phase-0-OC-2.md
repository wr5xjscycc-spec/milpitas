# Phase 0 — OC-2 brief: Scaffold + Contract code (GOES FIRST)

You are OC-2. You run FIRST and alone in Phase 0. OC-3 and OC-4 wait for your commit.

**Read first:** `project_overview.md`, `docs/coordination/CONTRACT.md` (authoritative).

**Deliverables (own these dirs only): repo root scaffold, `echomind/config.py`, `echomind/schemas/`, `echomind/db/`.**
1. `uv` project: `pyproject.toml` (deps: fastapi, uvicorn, pydantic, pydantic-settings, sqlalchemy>=2, alembic, psycopg[binary], redis, langgraph, anthropic, openai, httpx, pytest, pytest-asyncio, fakeredis, ruff). Create `uv.lock` via `uv lock`.
2. `echomind/` package skeleton with the dirs from CONTRACT §0 (empty `__init__.py` placeholders for `llm/`, `data/`, `agents/`, `graph/`, `api/` so OC-3/OC-4 can drop files in).
3. `echomind/config.py` — `Settings` per CONTRACT §5.
4. `echomind/schemas/` — every Pydantic model + enum in CONTRACT §1, exact names/fields.
5. `echomind/db/` — SQLAlchemy 2.0 models per §4, `get_session()`, Alembic init + first migration, and `redis_state.py` typed helper wrapping every key in CONTRACT §2.
6. `docker-compose.yml` — Postgres 16 + Redis 7 matching `.env` DATABASE_URL/REDIS_URL. `Makefile` with `up`, `test`, `lint`, `fmt`.
7. FastAPI app stub `echomind/api/app.py` with `GET /health` returning `{"status":"ok"}`.
8. Tests `tests/schemas/`, `tests/db/`: round-trip every schema (`model_dump_json`/`model_validate`), and test `redis_state.py` against `fakeredis`. `pytest -m "not integration"` MUST pass with no infra.

**Constraints:** match CONTRACT names EXACTLY (other workers import them). Read keys only via `config.Settings`. No secrets in code. If the contract is wrong/insufficient, STOP and say so in your sentinel — don't invent a different shape.

**On finish:** `ruff format . && ruff check --fix .`, run `uv run pytest -m "not integration"`, then `git add -A && git commit -m "phase0(OC-2): scaffold + schemas + db + config"`. Write `/tmp/echomind-result-w654251f463dbfc-2-p0.md` with: what you built, file list, the exact test command, and its PASS/FAIL output tail. End the file with a line containing only `===DONE===`.
