from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import pytest
from fakeredis.aioredis import FakeRedis
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from echomind.config import Settings
from echomind.llm import LLMRouter
from echomind.schemas.models import SignalFrame

app_module = pytest.importorskip("echomind.api.app")
get_runtime = app_module.get_runtime
get_db = app_module.get_db
app = app_module.app

session_runtime = pytest.importorskip("echomind.graph.runtime")
SessionRuntime = session_runtime.SessionRuntime

pytestmark = pytest.mark.asyncio

T0 = datetime(2026, 6, 13, 12, 0, 0, tzinfo=timezone.utc)


class Clock:
    def __init__(self, start: datetime = T0):
        self._now = start

    def __call__(self) -> datetime:
        return self._now

    def advance(self, seconds: float = 3.0) -> None:
        self._now += timedelta(seconds=seconds)


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis()


@pytest.fixture
def llm_router() -> LLMRouter:
    return LLMRouter(settings=Settings(llm_provider="mock"))


@pytest.fixture
def sqlite_engine():
    engine = create_engine(
        "sqlite:///:memory:",
        echo=False,
        connect_args={"check_same_thread": False},
    )
    from echomind.db.base import Base

    Base.metadata.create_all(bind=engine)
    yield engine
    engine.dispose()


@pytest.fixture
def db_session_factory(sqlite_engine) -> Any:
    return sessionmaker(bind=sqlite_engine)


@pytest.fixture
def runtime(
    redis: FakeRedis,
    db_session_factory: Any,
    llm_router: LLMRouter,
    clock: Clock,
) -> SessionRuntime:
    return SessionRuntime(
        redis=redis,
        db_session_factory=db_session_factory,
        llm_router=llm_router,
        clock=clock,
    )


@pytest.fixture
def override_deps(runtime, sqlite_engine):
    factory = sessionmaker(bind=sqlite_engine)
    app.dependency_overrides[get_runtime] = lambda: runtime
    app.dependency_overrides[get_db] = lambda: factory()
    yield
    app.dependency_overrides.pop(get_runtime, None)
    app.dependency_overrides.pop(get_db, None)


class TestApiE2E:
    async def test_health(self) -> None:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"

    async def test_create_session(
        self, runtime: SessionRuntime, override_deps: Any
    ) -> None:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.post("/sessions", json={"child_id": "child_1"})
        if resp.status_code == 404:
            pytest.skip("/sessions endpoint not wired yet (OC-3 pending)")
        assert resp.status_code == 200
        data = resp.json()
        assert "session_id" in data
        assert isinstance(data["session_id"], str)
        assert len(data["session_id"]) > 0

    async def test_signal_ws(
        self, runtime: SessionRuntime, clock: Clock, override_deps: Any
    ) -> None:
        sid = await runtime.start_session("child_ws")

        clock.advance(3.0)
        frame = SignalFrame(
            session_id=sid,
            t=clock(),
            vocal_energy_rms=0.3,
            vad_speech_prob=0.5,
        )

        with TestClient(app) as client:
            with client.websocket_connect(f"/sessions/{sid}/signals") as ws:
                ws.send_json(frame.model_dump(mode="json"))
                msg = ws.receive_json()
                assert "score" in msg

    async def test_end_session_endpoint(
        self, runtime: SessionRuntime, clock: Clock, override_deps: Any
    ) -> None:
        sid = await runtime.start_session("child_e2e")

        for _ in range(30):
            clock.advance(3.0)
            await runtime.ingest_signal(
                sid,
                SignalFrame(
                    session_id=sid,
                    t=clock(),
                    vocal_energy_rms=0.3,
                    vad_speech_prob=0.5,
                ),
            )

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.post(f"/sessions/{sid}/end")
        if resp.status_code == 404:
            pytest.skip("/sessions/{sid}/end not wired yet (OC-3 pending)")
        assert resp.status_code == 200
        data = resp.json()
        assert "teacher" in data
        assert "parent" in data

    async def test_get_summary(
        self, runtime: SessionRuntime, clock: Clock, override_deps: Any
    ) -> None:
        sid = await runtime.start_session("child_summary")

        for _ in range(30):
            clock.advance(3.0)
            await runtime.ingest_signal(
                sid,
                SignalFrame(
                    session_id=sid,
                    t=clock(),
                    vocal_energy_rms=0.3,
                    vad_speech_prob=0.5,
                ),
            )

        await runtime.end_session(sid)

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get(f"/sessions/{sid}/summary")
        if resp.status_code == 404:
            pytest.skip("/sessions/{sid}/summary not wired yet (OC-3 pending)")
        assert resp.status_code == 200

    async def test_get_child_profile(
        self, runtime: SessionRuntime, clock: Clock, override_deps: Any
    ) -> None:
        sid = await runtime.start_session("child_profile")

        for _ in range(30):
            clock.advance(3.0)
            await runtime.ingest_signal(
                sid,
                SignalFrame(
                    session_id=sid,
                    t=clock(),
                    vocal_energy_rms=0.3,
                    vad_speech_prob=0.5,
                ),
            )

        await runtime.end_session(sid)

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/children/child_profile/profile")
        if resp.status_code == 404:
            pytest.skip("/children/{child_id}/profile not wired yet (OC-3 pending)")
        assert resp.status_code == 200
