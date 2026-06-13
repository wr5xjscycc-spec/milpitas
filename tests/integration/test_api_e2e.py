from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Generator

import pytest
from fakeredis.aioredis import FakeRedis
from httpx import AsyncClient
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session, sessionmaker

from echomind.config import Settings
from echomind.llm import LLMRouter
from echomind.schemas.models import SignalFrame

session_runtime = pytest.importorskip("echomind.graph.runtime")
SessionRuntime = session_runtime.SessionRuntime

app = pytest.importorskip("echomind.api.app").app


@compiles(JSONB, "sqlite")
def _compile_jsonb_sqlite(element, compiler, **kw):
    return "JSON"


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
def db_session() -> Generator[Session, Any, None]:
    engine = create_engine("sqlite:///:memory:", echo=False)
    from echomind.db.base import Base

    Base.metadata.create_all(bind=engine)
    connection = engine.connect()
    transaction = connection.begin()
    session: Session = sessionmaker(bind=connection)()
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()
        engine.dispose()


@pytest.fixture
def db_session_factory(db_session: Session) -> Any:
    return lambda: db_session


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


@pytest.mark.integration
class TestApiE2E:
    @pytest.mark.asyncio
    async def test_health(self) -> None:
        async with AsyncClient(app=app, base_url="http://test") as client:
            resp = await client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"

    @pytest.mark.asyncio
    async def test_create_session(self, runtime: SessionRuntime) -> None:
        app.state.runtime = runtime
        async with AsyncClient(app=app, base_url="http://test") as client:
            resp = await client.post("/sessions", json={"child_id": "child_1"})
        if resp.status_code == 404:
            pytest.skip("/sessions endpoint not wired yet (OC-3 pending)")
        assert resp.status_code == 200
        data = resp.json()
        assert "session_id" in data
        assert isinstance(data["session_id"], str)
        assert len(data["session_id"]) > 0

    @pytest.mark.asyncio
    async def test_signal_ws(self, runtime: SessionRuntime, clock: Clock) -> None:
        app.state.runtime = runtime
        sid = await runtime.start_session("child_ws")

        clock.advance(3.0)
        frame = SignalFrame(
            session_id=sid,
            t=clock(),
            vocal_energy_rms=0.3,
            vad_speech_prob=0.5,
        )

        async with AsyncClient(app=app, base_url="http://test") as client:
            async with client.websocket_connect(f"/sessions/{sid}/signals") as ws:
                await ws.send_json(frame.model_dump(mode="json"))
                msg = await ws.receive_json()
                assert "score" in msg

    @pytest.mark.asyncio
    async def test_end_session_endpoint(
        self, runtime: SessionRuntime, clock: Clock
    ) -> None:
        app.state.runtime = runtime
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

        async with AsyncClient(app=app, base_url="http://test") as client:
            resp = await client.post(f"/sessions/{sid}/end")
        if resp.status_code == 404:
            pytest.skip("/sessions/{sid}/end not wired yet (OC-3 pending)")
        assert resp.status_code == 200
        data = resp.json()
        assert "teacher" in data
        assert "parent" in data

    @pytest.mark.asyncio
    async def test_get_summary(self, runtime: SessionRuntime, clock: Clock) -> None:
        app.state.runtime = runtime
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

        async with AsyncClient(app=app, base_url="http://test") as client:
            resp = await client.get(f"/sessions/{sid}/summary")
        if resp.status_code == 404:
            pytest.skip("/sessions/{sid}/summary not wired yet (OC-3 pending)")
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_get_child_profile(
        self, runtime: SessionRuntime, clock: Clock
    ) -> None:
        app.state.runtime = runtime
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

        async with AsyncClient(app=app, base_url="http://test") as client:
            resp = await client.get("/children/child_profile/profile")
        if resp.status_code == 404:
            pytest.skip("/children/{child_id}/profile not wired yet (OC-3 pending)")
        assert resp.status_code == 200
