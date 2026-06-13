from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fakeredis.aioredis import FakeRedis
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker

from echomind.config import Settings
from echomind.db.base import Base
from echomind.graph.runtime import SessionRuntime
from echomind.llm import LLMRouter
from echomind.schemas.models import (
    EngagementSample,
    GradeOutcome,
    GradeResult,
    SignalFrame,
    TouchEvent,
)


@compiles(JSONB, "sqlite")
def _compile_jsonb_sqlite(type_, compiler, **kw):
    return "JSON"


class DeterministicClock:
    def __init__(self, start: datetime | None = None):
        self._now = start or datetime.now(timezone.utc)

    def __call__(self) -> datetime:
        return self._now

    def advance(self, seconds: float) -> None:
        self._now += timedelta(seconds=seconds)


@pytest.fixture
def settings():
    return Settings(llm_provider="mock")


@pytest.fixture
def llm_router(settings):
    return LLMRouter(settings)


@pytest.fixture
def redis():
    return FakeRedis()


@pytest.fixture
def engine():
    eng = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(eng)
    return eng


@pytest.fixture
def db_factory(engine):
    testing_session = sessionmaker(bind=engine)
    return testing_session


@pytest.fixture
def clock():
    return DeterministicClock(datetime(2026, 6, 13, 12, 0, 0, tzinfo=timezone.utc))


@pytest.fixture
async def runtime(redis, llm_router, db_factory, clock):
    rt = SessionRuntime(redis, db_factory, llm_router, clock=clock)
    return rt


def _frame(
    session_id: str, t: datetime, rms: float = 0.5, vad: float = 0.3
) -> SignalFrame:
    return SignalFrame(
        session_id=session_id,
        t=t,
        vocal_energy_rms=rms,
        vad_speech_prob=vad,
        touch_events=[TouchEvent(ts=t)],
    )


class TestStartSession:
    async def test_returns_session_id(self, runtime: SessionRuntime):
        sid = await runtime.start_session("child-1")
        assert isinstance(sid, str)
        assert len(sid) > 10

    async def test_initializes_redis_state(self, runtime: SessionRuntime, redis):
        sid = await runtime.start_session("child-1")
        from echomind.db.redis_state import RedisState

        rs = RedisState(redis)
        state = await rs.get_session_state(sid)
        assert state is not None
        assert state.get("phase") == "baseline"

        raw_cid = await redis.get(f"session:{sid}:child_id")
        assert raw_cid.decode() == "child-1"

    async def test_sets_concept_queue(self, runtime: SessionRuntime, redis):
        sid = await runtime.start_session("child-1")
        from echomind.db.redis_state import RedisState

        rs = RedisState(redis)
        queue = await rs.get_concept_queue(sid)
        assert queue is not None
        assert queue.session_id == sid
        assert len(queue.queue) > 0


class TestIngestSignal:
    async def test_returns_sample_on_tick(
        self, runtime: SessionRuntime, clock: DeterministicClock, redis
    ):
        sid = await runtime.start_session("child-1")

        f = _frame(sid, clock())
        result = await runtime.ingest_signal(sid, f)
        assert result is not None
        assert isinstance(result, EngagementSample)
        assert result.session_id == sid

    async def test_returns_none_during_sub_tick(
        self, runtime: SessionRuntime, clock: DeterministicClock
    ):
        sid = await runtime.start_session("child-1")

        f = _frame(sid, clock())
        result = await runtime.ingest_signal(sid, f)
        assert result is not None

        f = _frame(sid, clock())
        result = await runtime.ingest_signal(sid, f)
        assert result is None


class TestSubmitGrade:
    async def test_appends_grade_and_advances(
        self, runtime: SessionRuntime, redis, clock: DeterministicClock
    ):
        sid = await runtime.start_session("child-1")
        from echomind.db.redis_state import RedisState

        rs = RedisState(redis)
        queue = await rs.get_concept_queue(sid)

        current = queue.current

        grade = GradeResult(
            session_id=sid,
            t=clock(),
            concept_id=current,
            item_id="test-item-1",
            outcome=GradeOutcome.correct,
            latency_ms=500,
        )
        await runtime.submit_grade(sid, grade)

        grade2 = GradeResult(
            session_id=sid,
            t=clock(),
            concept_id=current,
            item_id="test-item-2",
            outcome=GradeOutcome.correct,
            latency_ms=400,
        )
        await runtime.submit_grade(sid, grade2)

        grade3 = GradeResult(
            session_id=sid,
            t=clock(),
            concept_id=current,
            item_id="test-item-3",
            outcome=GradeOutcome.correct,
            latency_ms=300,
        )
        await runtime.submit_grade(sid, grade3)

        grades = await rs.get_grade_log(sid)
        assert len(grades) == 3
        assert grades[0].outcome == GradeOutcome.correct

        concept_log = await rs.get_concept_log(sid)
        assert len(concept_log) == 3

    async def test_submit_grade_updates_game_state_total_stars(
        self, runtime: SessionRuntime, clock: DeterministicClock, redis
    ):
        sid = await runtime.start_session("child-1")
        from echomind.db.redis_state import RedisState

        rs = RedisState(redis)
        queue = await rs.get_concept_queue(sid)
        current = queue.current

        grade = GradeResult(
            session_id=sid,
            t=clock(),
            concept_id=current,
            item_id="test-item-1",
            outcome=GradeOutcome.correct,
            latency_ms=500,
        )
        await runtime.submit_grade(sid, grade)

        state = await runtime._gamification.get_game_state("child-1", session_id=sid)
        assert state.total_stars > 0


class TestEndSession:
    async def test_returns_summaries(
        self, runtime: SessionRuntime, clock: DeterministicClock, redis
    ):
        sid = await runtime.start_session("child-1")

        for _ in range(5):
            f = _frame(sid, clock())
            await runtime.ingest_signal(sid, f)
            clock.advance(0.5)

        clock.advance(2.0)

        ts, pu = await runtime.end_session(sid)

        assert ts is not None
        assert ts.child_id == "mock-child"
        assert ts.text != ""

        assert pu is not None
        assert pu.child_id == "mock-child"
        assert pu.text != ""

    async def test_persists_session_record(
        self, runtime: SessionRuntime, clock: DeterministicClock, redis, engine
    ):
        sid = await runtime.start_session("child-1")

        for _ in range(5):
            f = _frame(sid, clock())
            await runtime.ingest_signal(sid, f)
            clock.advance(0.5)

        clock.advance(2.0)

        await runtime.end_session(sid)

        from echomind.db.base import SessionRecordModel

        testing_session = sessionmaker(bind=engine)
        db = testing_session()
        try:
            record = (
                db.query(SessionRecordModel)
                .filter(SessionRecordModel.session_id == sid)
                .first()
            )
            assert record is not None
            assert record.child_id == "child-1"
        finally:
            db.close()
