from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Generator

import pytest
from fakeredis.aioredis import FakeRedis
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session, sessionmaker

from echomind.config import Settings
from echomind.llm import LLMRouter
from echomind.schemas.models import SignalFrame

session_runtime = pytest.importorskip("echomind.graph.runtime")
SessionRuntime = session_runtime.SessionRuntime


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


class TestCadence:
    @pytest.mark.asyncio
    async def test_three_second_tick_produces_samples(
        self, runtime: SessionRuntime, clock: Clock
    ) -> None:
        sid = await runtime.start_session("cadence_1")
        samples_received = 0
        n_ticks = 10

        for _ in range(n_ticks):
            clock.advance(3.0)
            frame = SignalFrame(
                session_id=sid,
                t=clock(),
                vocal_energy_rms=0.3,
                vad_speech_prob=0.5,
            )
            sample = await runtime.ingest_signal(sid, frame)
            if sample is not None:
                samples_received += 1

        assert samples_received == n_ticks, (
            f"Expected {n_ticks} samples from {n_ticks} ticks "
            f"at 3s cadence, got {samples_received}"
        )

    @pytest.mark.asyncio
    async def test_subtick_multiple_frames_yield_one_sample(
        self, runtime: SessionRuntime, clock: Clock
    ) -> None:
        sid = await runtime.start_session("cadence_2")

        # Multiple frames within the same 3s tick window
        clock.advance(1.0)
        f1 = SignalFrame(
            session_id=sid, t=clock(), vocal_energy_rms=0.3, vad_speech_prob=0.5
        )
        f2 = SignalFrame(
            session_id=sid, t=clock(), vocal_energy_rms=0.4, vad_speech_prob=0.6
        )
        f3 = SignalFrame(
            session_id=sid, t=clock(), vocal_energy_rms=0.35, vad_speech_prob=0.55
        )

        s1 = await runtime.ingest_signal(sid, f1)
        s2 = await runtime.ingest_signal(sid, f2)
        s3 = await runtime.ingest_signal(sid, f3)

        nones = sum(1 for s in (s1, s2, s3) if s is None)
        assert nones >= 2, (
            "At most 1 of 3 sub-tick frames should produce an "
            f"EngagementSample (got {3 - nones})"
        )
        nones = sum(1 for s in (s1, s2, s3) if s is not None)
        assert nones == 1, (
            f"Expected exactly 1 sample from 3 sub-tick frames, got {nones}"
        )

    @pytest.mark.asyncio
    async def test_cadence_with_clock_advance(
        self, runtime: SessionRuntime, clock: Clock
    ) -> None:
        sid = await runtime.start_session("cadence_3")
        samples = []

        for _ in range(5):
            clock.advance(3.0)
            frame = SignalFrame(
                session_id=sid,
                t=clock(),
                vocal_energy_rms=0.3,
                vad_speech_prob=0.5,
            )
            sample = await runtime.ingest_signal(sid, frame)
            if sample is not None:
                samples.append(sample)

        assert len(samples) == 5
        for i in range(1, len(samples)):
            delta = (samples[i].t - samples[i - 1].t).total_seconds()
            assert delta == 3.0, (
                f"Expected 3.0s between consecutive samples, got {delta}s"
            )
