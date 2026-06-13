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
from echomind.schemas.enums import GradeOutcome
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


class TestDemoFlow:
    @pytest.mark.asyncio
    async def test_demo_steps_1_through_6(
        self, runtime: SessionRuntime, clock: Clock
    ) -> None:
        """Encode the 5-minute judge demo (project_overview §8 steps 1-6)."""

        # Step 1: Start session — baseline calibration phase
        sid = await runtime.start_session("demo_child")
        assert isinstance(sid, str)
        assert len(sid) > 0

        for _ in range(5):
            clock.advance(3.0)
            sample = await runtime.ingest_signal(
                sid, _frame(sid, clock, vocal_energy_rms=0.3, vad_speech_prob=0.5)
            )
            if sample is not None:
                assert sample.is_baseline_phase is True
                break

        # Advance 90s to finish baseline
        for _ in range(25):
            clock.advance(3.0)
            await runtime.ingest_signal(
                sid, _frame(sid, clock, vocal_energy_rms=0.3, vad_speech_prob=0.5)
            )

        # Step 2: Play normally for ~60s — high stable engagement
        for _ in range(20):
            clock.advance(3.0)
            sample = await runtime.ingest_signal(
                sid,
                _frame(
                    sid,
                    clock,
                    vocal_energy_rms=0.8,
                    vad_speech_prob=0.9,
                    prompt_shown_at=clock() - timedelta(seconds=1),
                    first_interaction_at=clock() - timedelta(milliseconds=500),
                ),
            )
            if sample is not None and not sample.is_baseline_phase:
                assert sample.score > 0.5, (
                    f"Expected high engagement score during normal play, "
                    f"got {sample.score}"
                )

        # Step 3: Trigger disengagement — stop interacting, go silent
        for _ in range(5):
            clock.advance(3.0)
            await runtime.ingest_signal(
                sid,
                _frame(
                    sid,
                    clock,
                    vocal_energy_rms=0.01,
                    vad_speech_prob=0.01,
                    prompt_shown_at=clock() - timedelta(seconds=15),
                    first_interaction_at=clock(),
                ),
            )

        # Assert Agent 2 rule-based fired ModalityShift
        from echomind.db.redis_state import RedisState

        redis_state = RedisState(runtime.redis)
        log = await redis_state.get_intervention_log(sid)
        assert len(log) >= 1, (
            "Step 3: Agent 2 should have fired a ModalityShift after sustained "
            "disengagement"
        )

        # Step 4: Resume interaction — score recovers
        for _ in range(10):
            clock.advance(3.0)
            sample = await runtime.ingest_signal(
                sid,
                _frame(
                    sid,
                    clock,
                    vocal_energy_rms=0.75,
                    vad_speech_prob=0.85,
                    prompt_shown_at=clock() - timedelta(seconds=1),
                    first_interaction_at=clock() - timedelta(milliseconds=400),
                ),
            )
            if sample is not None and not sample.is_baseline_phase:
                pass

        # Step 5: Complete a Perseus exercise — grade updates concept queue
        grade = GradeResult(
            session_id=sid,
            t=clock(),
            concept_id="counting_1_5",
            item_id="counting_1_5_item_1",
            outcome=GradeOutcome.correct,
        )
        await runtime.submit_grade(sid, grade)

        queue = await redis_state.get_concept_queue(sid)
        assert queue is not None
        assert queue.current is not None, "Step 5: ConceptQueue should advance"

        grades = await redis_state.get_grade_log(sid)
        assert len(grades) >= 1

        # Also submit an incorrect grade to test deferral
        bad_grade = GradeResult(
            session_id=sid,
            t=clock(),
            concept_id="phoneme_awareness",
            item_id="phoneme_awareness_initial_sounds_item_1",
            outcome=GradeOutcome.incorrect,
        )
        await runtime.submit_grade(sid, bad_grade)

        # Step 6: End session — Agent 4 generates summaries
        teacher_summary, parent_update = await runtime.end_session(sid)

        assert isinstance(teacher_summary, TeacherSummary)
        assert isinstance(parent_update, ParentUpdate)
        assert len(teacher_summary.text) > 0
        assert len(parent_update.text) > 0
        assert teacher_summary.generated_at is not None
        assert parent_update.generated_at is not None
