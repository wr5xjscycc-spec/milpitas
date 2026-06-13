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
from echomind.schemas.enums import GradeOutcome, InterventionTrigger
from echomind.schemas.models import (
    GradeResult,
    ParentUpdate,
    SignalFrame,
    TeacherSummary,
)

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


def _frame(
    session_id: str,
    clock: Clock,
    vocal_energy_rms: float = 0.3,
    vad_speech_prob: float = 0.5,
    prompt_shown_at: datetime | None = None,
    first_interaction_at: datetime | None = None,
) -> SignalFrame:
    return SignalFrame(
        session_id=session_id,
        t=clock(),
        vocal_energy_rms=vocal_energy_rms,
        vad_speech_prob=vad_speech_prob,
        prompt_shown_at=prompt_shown_at,
        first_interaction_at=first_interaction_at,
    )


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


class TestFullSessionLifecycle:
    @pytest.mark.asyncio
    async def test_baseline_phase_produces_engagement_samples(
        self, runtime: SessionRuntime, clock: Clock
    ) -> None:
        sid = await runtime.start_session("child_1")
        assert isinstance(sid, str)
        assert len(sid) > 0

        baseline_count = 0
        for _ in range(5):
            clock.advance(3.0)
            frame = _frame(sid, clock)
            sample = await runtime.ingest_signal(sid, frame)
            if sample is not None:
                assert sample.is_baseline_phase is True
                assert sample.score == 0.5
                baseline_count += 1

        assert baseline_count > 0

    @pytest.mark.asyncio
    async def test_full_session_lifecycle(
        self, runtime: SessionRuntime, clock: Clock
    ) -> None:
        sid = await runtime.start_session("child_1")

        for _ in range(30):
            clock.advance(3.0)
            frame = _frame(sid, clock)
            await runtime.ingest_signal(sid, frame)

        clock.advance(3.0)
        engaged = _frame(
            sid,
            clock,
            vocal_energy_rms=0.8,
            vad_speech_prob=0.9,
            prompt_shown_at=clock(),
            first_interaction_at=clock() + timedelta(milliseconds=300),
        )
        sample = await runtime.ingest_signal(sid, engaged)
        assert sample is not None
        assert sample.is_baseline_phase is False
        assert sample.score > 0.5

        for _ in range(5):
            clock.advance(3.0)
            frame = _frame(
                sid,
                clock,
                vocal_energy_rms=0.05,
                vad_speech_prob=0.02,
                prompt_shown_at=clock() - timedelta(seconds=10),
                first_interaction_at=clock(),
            )
            await runtime.ingest_signal(sid, frame)

    @pytest.mark.asyncio
    async def test_modality_shift_on_disengagement(
        self, runtime: SessionRuntime, clock: Clock
    ) -> None:
        sid = await runtime.start_session("child_1")

        for _ in range(30):
            clock.advance(3.0)
            await runtime.ingest_signal(sid, _frame(sid, clock))

        clock.advance(3.0)
        await runtime.ingest_signal(
            sid,
            _frame(
                sid,
                clock,
                vocal_energy_rms=0.8,
                vad_speech_prob=0.9,
            ),
        )

        for _ in range(5):
            clock.advance(3.0)
            frame = _frame(
                sid,
                clock,
                vocal_energy_rms=0.02,
                vad_speech_prob=0.01,
            )
            await runtime.ingest_signal(sid, frame)

        from echomind.db.redis_state import RedisState

        redis_state = RedisState(runtime.redis)
        log = await redis_state.get_intervention_log(sid)
        assert len(log) >= 1, (
            "Agent 2 (rule-based) should have fired a ModalityShift "
            "after sustained low engagement"
        )
        assert log[0].triggered_by in (
            InterventionTrigger.debounce,
            InterventionTrigger.hard_floor,
        )

    @pytest.mark.asyncio
    async def test_grade_advances_queue(
        self, runtime: SessionRuntime, clock: Clock
    ) -> None:
        sid = await runtime.start_session("child_1")

        for _ in range(30):
            clock.advance(3.0)
            await runtime.ingest_signal(sid, _frame(sid, clock))

        clock.advance(3.0)
        await runtime.ingest_signal(
            sid,
            _frame(sid, clock, vocal_energy_rms=0.8, vad_speech_prob=0.9),
        )

        grade = GradeResult(
            session_id=sid,
            t=clock(),
            concept_id="counting_1_5",
            item_id="item_001",
            outcome=GradeOutcome.correct,
        )
        await runtime.submit_grade(sid, grade)

        from echomind.db.redis_state import RedisState

        redis_state = RedisState(runtime.redis)
        queue = await redis_state.get_concept_queue(sid)
        assert queue is not None
        assert queue.current is not None

        grades = await redis_state.get_grade_log(sid)
        assert len(grades) == 1
        assert grades[0].outcome == GradeOutcome.correct

    @pytest.mark.asyncio
    async def test_end_session_persists_data(
        self, runtime: SessionRuntime, clock: Clock, db_session: Session
    ) -> None:
        sid = await runtime.start_session("child_1")

        for _ in range(30):
            clock.advance(3.0)
            await runtime.ingest_signal(sid, _frame(sid, clock))

        clock.advance(3.0)
        await runtime.ingest_signal(
            sid,
            _frame(sid, clock, vocal_energy_rms=0.8, vad_speech_prob=0.9),
        )

        for _ in range(3):
            clock.advance(3.0)
            await runtime.ingest_signal(
                sid,
                _frame(sid, clock, vocal_energy_rms=0.05, vad_speech_prob=0.01),
            )

        teacher_summary, parent_update = await runtime.end_session(sid)

        assert isinstance(teacher_summary, TeacherSummary)
        assert isinstance(parent_update, ParentUpdate)
        assert teacher_summary.text != ""
        assert parent_update.text != ""
        assert teacher_summary.generated_at is not None
        assert parent_update.generated_at is not None

        from echomind.db.base import (
            ChildProfileModel,
            ParentUpdateModel,
            SessionRecordModel,
            TeacherSummaryModel,
        )

        profile = (
            db_session.query(ChildProfileModel)
            .filter(ChildProfileModel.child_id == "child_1")
            .first()
        )
        assert profile is not None

        record = (
            db_session.query(SessionRecordModel)
            .filter(SessionRecordModel.session_id == sid)
            .first()
        )
        assert record is not None

        ts = (
            db_session.query(TeacherSummaryModel)
            .filter(TeacherSummaryModel.session_id == sid)
            .first()
        )
        assert ts is not None

        pu = (
            db_session.query(ParentUpdateModel)
            .filter(ParentUpdateModel.session_id == sid)
            .first()
        )
        assert pu is not None

    @pytest.mark.asyncio
    async def test_concurrent_sessions_isolated(
        self, runtime: SessionRuntime, clock: Clock
    ) -> None:
        sid1 = await runtime.start_session("child_1")
        sid2 = await runtime.start_session("child_2")

        assert sid1 != sid2

        for _ in range(30):
            clock.advance(3.0)
            await runtime.ingest_signal(sid1, _frame(sid1, clock))
            await runtime.ingest_signal(sid2, _frame(sid2, clock))

        clock.advance(3.0)
        await runtime.ingest_signal(
            sid1,
            _frame(sid1, clock, vocal_energy_rms=0.8, vad_speech_prob=0.9),
        )
        await runtime.ingest_signal(
            sid2,
            _frame(sid2, clock, vocal_energy_rms=0.8, vad_speech_prob=0.9),
        )

        from echomind.db.redis_state import RedisState

        redis_state = RedisState(runtime.redis)
        queue1 = await redis_state.get_concept_queue(sid1)
        queue2 = await redis_state.get_concept_queue(sid2)
        assert queue1 is not None
        assert queue2 is not None

        t1_s, t1_p = await runtime.end_session(sid1)
        t2_s, t2_p = await runtime.end_session(sid2)

        assert isinstance(t1_s, TeacherSummary)
        assert isinstance(t2_s, TeacherSummary)
        assert t1_s.text != ""
        assert t2_s.text != ""
