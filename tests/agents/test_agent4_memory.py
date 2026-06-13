from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Generator

import pytest
from fakeredis.aioredis import FakeRedis
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session, sessionmaker

from echomind.agents.agent4_memory import MemoryAgent
from echomind.db.base import (
    Base,
    ChildProfileModel,
    ParentUpdateModel,
    SessionRecordModel,
    TeacherSummaryModel,
)
from echomind.db.redis_state import RedisState
from echomind.llm.router import LLMRouter
from echomind.schemas.enums import (
    GradeOutcome,
    InterventionTrigger,
    MasteryStatus,
    ModalityChannel,
)
from echomind.schemas.models import (
    ChildProfile,
    ConceptLogEntry,
    EngagementSample,
    GradeResult,
    InterventionRecord,
    ParentUpdate,
    SessionRecord,
    TeacherSummary,
)


@compiles(JSONB, "sqlite")
def _compile_jsonb_sqlite(element, compiler, **kw):
    return "JSON"


TEST_SETTINGS = None  # will be loaded lazily to respect env
_router: LLMRouter | None = None


def _get_router() -> LLMRouter:
    global _router
    if _router is None:
        from echomind.config import Settings

        _router = LLMRouter(settings=Settings(llm_provider="mock"))
    return _router


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis()


@pytest.fixture
def redis_state(redis: FakeRedis) -> RedisState:
    return RedisState(redis)


@pytest.fixture
def db_session() -> Generator[Session, Any, None]:
    engine = create_engine("sqlite:///:memory:", echo=False)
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
def agent(
    redis_state: RedisState,
    db_session: Session,
) -> MemoryAgent:
    return MemoryAgent(
        redis_state=redis_state,
        db_session=db_session,
        llm_router=_get_router(),
    )


def _ts(delta_seconds: int = 0) -> datetime:
    return datetime.now(timezone.utc) + timedelta(seconds=delta_seconds)


class TestSessionRecordAssembly:
    @pytest.mark.asyncio
    async def test_assembles_record_from_redis(
        self, agent: MemoryAgent, redis_state: RedisState
    ) -> None:
        t0 = _ts()
        await redis_state.set_session_state(
            "sess_1",
            score="0.8",
            baseline="0.5",
            phase="ended",
            current_concept="counting_1_5",
        )
        await redis_state.push_engagement(
            "sess_1",
            EngagementSample(
                session_id="sess_1",
                t=t0,
                score=0.7,
                baseline=0.5,
                vocal_energy=0.3,
            ),
        )
        await redis_state.push_intervention(
            "sess_1",
            InterventionRecord(
                session_id="sess_1",
                t=t0,
                channel=ModalityChannel.quiet_reset,
                intensity=0.8,
                triggered_by=InterventionTrigger.hard_floor,
                engagement_before=0.12,
                recovered=True,
                recovery_time_s=12.0,
                recovery_held_s=30.0,
            ),
        )
        await redis_state.push_concept_log(
            "sess_1",
            ConceptLogEntry(
                session_id="sess_1",
                t=t0,
                concept_id="counting_1_5",
                outcome=GradeOutcome.correct,
            ),
        )
        await redis_state.push_grade(
            "sess_1",
            GradeResult(
                session_id="sess_1",
                t=t0,
                concept_id="counting_1_5",
                item_id="item_001",
                outcome=GradeOutcome.correct,
            ),
        )

        result = await agent.process_session("sess_1", "child_1")
        sr: SessionRecord = result["session_record"]

        assert sr.session_id == "sess_1"
        assert sr.child_id == "child_1"
        assert sr.baseline == 0.5
        assert len(sr.engagement_timeseries) == 1
        assert len(sr.intervention_log) == 1
        assert len(sr.concept_log) == 1
        assert len(sr.grade_results) == 1
        assert sr.intervention_log[0].channel == ModalityChannel.quiet_reset
        assert sr.grade_results[0].outcome == GradeOutcome.correct

    @pytest.mark.asyncio
    async def test_handles_empty_redis_gracefully(
        self, agent: MemoryAgent, redis_state: RedisState
    ) -> None:
        await redis_state.set_session_state("sess_empty", phase="ended")
        result = await agent.process_session("sess_empty", "child_empty")
        sr: SessionRecord = result["session_record"]

        assert sr.session_id == "sess_empty"
        assert sr.child_id == "child_empty"
        assert len(sr.engagement_timeseries) == 0
        assert len(sr.intervention_log) == 0
        assert len(sr.concept_log) == 0
        assert len(sr.grade_results) == 0
        assert sr.baseline == 0.0
        assert sr.ended_at >= sr.started_at


class TestModalityWeights:
    def test_increases_weight_on_recovery(self) -> None:
        t0 = _ts()
        interventions = [
            InterventionRecord(
                session_id="s1",
                t=t0,
                channel=ModalityChannel.rhythm_led,
                intensity=0.5,
                triggered_by=InterventionTrigger.debounce,
                engagement_before=0.3,
                recovered=True,
            )
        ]
        result = MemoryAgent._compute_modality_weights(interventions, {})
        assert result["rhythm_led"] > result["character_led"]
        assert result["rhythm_led"] > result["quiet_reset"]

    def test_decreases_weight_on_failed_recovery(self) -> None:
        t0 = _ts()
        interventions = [
            InterventionRecord(
                session_id="s1",
                t=t0,
                channel=ModalityChannel.quiet_reset,
                intensity=0.8,
                triggered_by=InterventionTrigger.hard_floor,
                engagement_before=0.1,
                recovered=False,
            )
        ]
        result = MemoryAgent._compute_modality_weights(interventions, {})
        assert result["quiet_reset"] < result["rhythm_led"]

    def test_ignores_none_recovery(self) -> None:
        t0 = _ts()
        interventions = [
            InterventionRecord(
                session_id="s1",
                t=t0,
                channel=ModalityChannel.color_flood,
                intensity=0.5,
                triggered_by=InterventionTrigger.debounce,
                engagement_before=0.4,
                recovered=None,
            )
        ]
        existing = {
            ch: 0.5
            for ch in [
                "rhythm_led",
                "character_led",
                "color_flood",
                "quiet_reset",
                "novelty_drop",
            ]
        }
        result = MemoryAgent._compute_modality_weights(interventions, existing)
        for ch in result:
            assert abs(result[ch] - 0.2) < 0.01

    def test_normalizes_weights(self) -> None:
        t0 = _ts()
        interventions = [
            InterventionRecord(
                session_id="s1",
                t=t0,
                channel=ModalityChannel.rhythm_led,
                intensity=0.5,
                triggered_by=InterventionTrigger.debounce,
                engagement_before=0.3,
                recovered=True,
            )
            for _ in range(10)
        ]
        result = MemoryAgent._compute_modality_weights(interventions, {})
        total = sum(result.values())
        assert abs(total - 1.0) < 0.01

    def test_carries_forward_existing_weights(self) -> None:
        t0 = _ts()
        existing = {
            "rhythm_led": 0.6,
            "character_led": 0.3,
            "color_flood": 0.3,
            "quiet_reset": 0.2,
            "novelty_drop": 0.1,
        }
        interventions = [
            InterventionRecord(
                session_id="s1",
                t=t0,
                channel=ModalityChannel.rhythm_led,
                intensity=0.5,
                triggered_by=InterventionTrigger.debounce,
                engagement_before=0.3,
                recovered=True,
            )
        ]
        result = MemoryAgent._compute_modality_weights(interventions, existing)
        assert result["rhythm_led"] > result["novelty_drop"]


class TestConceptMastery:
    def test_all_correct_becomes_progressing(self) -> None:
        t0 = _ts()
        grades = [
            GradeResult(
                session_id="s1",
                t=t0,
                concept_id="counting_1_5",
                item_id="i1",
                outcome=GradeOutcome.correct,
            )
        ]
        result = MemoryAgent._compute_concept_mastery(grades, {})
        assert result["counting_1_5"] == MasteryStatus.progressing

    def test_three_correct_becomes_mastered(self) -> None:
        t0 = _ts()
        grades = [
            GradeResult(
                session_id="s1",
                t=t0,
                concept_id="counting_1_5",
                item_id=f"i{n}",
                outcome=GradeOutcome.correct,
            )
            for n in range(3)
        ]
        result = MemoryAgent._compute_concept_mastery(grades, {})
        assert result["counting_1_5"] == MasteryStatus.mastered

    def test_all_incorrect_becomes_needs_revisit(self) -> None:
        t0 = _ts()
        grades = [
            GradeResult(
                session_id="s1",
                t=t0,
                concept_id="phoneme_awareness",
                item_id="i1",
                outcome=GradeOutcome.incorrect,
            )
        ]
        result = MemoryAgent._compute_concept_mastery(grades, {})
        assert result["phoneme_awareness"] == MasteryStatus.needs_revisit

    def test_mixed_verdict_progressing_when_correct_outweighs(self) -> None:
        t0 = _ts()
        grades = [
            GradeResult(
                session_id="s1",
                t=t0,
                concept_id="shape_recognition",
                item_id="i1",
                outcome=GradeOutcome.correct,
            ),
            GradeResult(
                session_id="s1",
                t=t0,
                concept_id="shape_recognition",
                item_id="i2",
                outcome=GradeOutcome.correct,
            ),
            GradeResult(
                session_id="s1",
                t=t0,
                concept_id="shape_recognition",
                item_id="i3",
                outcome=GradeOutcome.incorrect,
            ),
        ]
        result = MemoryAgent._compute_concept_mastery(grades, {})
        assert result["shape_recognition"] == MasteryStatus.progressing

    def test_mixed_verdict_needs_revisit_when_incorrect_outweighs(self) -> None:
        t0 = _ts()
        grades = [
            GradeResult(
                session_id="s1",
                t=t0,
                concept_id="rhyme_recognition",
                item_id="i1",
                outcome=GradeOutcome.incorrect,
            ),
            GradeResult(
                session_id="s1",
                t=t0,
                concept_id="rhyme_recognition",
                item_id="i2",
                outcome=GradeOutcome.correct,
            ),
            GradeResult(
                session_id="s1",
                t=t0,
                concept_id="rhyme_recognition",
                item_id="i3",
                outcome=GradeOutcome.incorrect,
            ),
        ]
        result = MemoryAgent._compute_concept_mastery(grades, {})
        assert result["rhyme_recognition"] == MasteryStatus.needs_revisit

    def test_mastered_stays_mastered_unless_outweighed(self) -> None:
        t0 = _ts()
        existing = {"counting_1_5": MasteryStatus.mastered.value}
        grades = [
            GradeResult(
                session_id="s1",
                t=t0,
                concept_id="counting_1_5",
                item_id="i1",
                outcome=GradeOutcome.correct,
            )
        ]
        result = MemoryAgent._compute_concept_mastery(grades, existing)
        assert result["counting_1_5"] == MasteryStatus.mastered

    def test_mastered_downgraded_on_many_incorrect(self) -> None:
        t0 = _ts()
        existing = {"counting_1_5": MasteryStatus.mastered.value}
        grades = [
            GradeResult(
                session_id="s1",
                t=t0,
                concept_id="counting_1_5",
                item_id=f"i{n}",
                outcome=GradeOutcome.incorrect,
            )
            for n in range(3)
        ]
        result = MemoryAgent._compute_concept_mastery(grades, existing)
        assert result["counting_1_5"] == MasteryStatus.needs_revisit

    def test_skipped_does_not_change_status(self) -> None:
        t0 = _ts()
        grades = [
            GradeResult(
                session_id="s1",
                t=t0,
                concept_id="cause_effect",
                item_id="i1",
                outcome=GradeOutcome.skipped,
            )
        ]
        result = MemoryAgent._compute_concept_mastery(grades, {})
        assert "cause_effect" not in result

    def test_preserves_existing_concepts_not_in_grades(self) -> None:
        existing = {"existing_concept": MasteryStatus.progressing.value}
        result = MemoryAgent._compute_concept_mastery([], existing)
        assert result["existing_concept"] == MasteryStatus.progressing


class TestTimeOfDayPattern:
    def test_creates_new_entry(self) -> None:
        now = _ts()
        samples = [
            EngagementSample(
                session_id="s1",
                t=now,
                score=0.8,
                baseline=0.5,
                vocal_energy=0.3,
            )
        ]
        result = MemoryAgent._compute_time_of_day_pattern(now, samples, {})
        hour = now.strftime("%H")
        assert hour in result
        assert result[hour] == 0.8

    def test_smooths_existing_entry(self) -> None:
        now = _ts()
        hour = now.strftime("%H")
        existing = {hour: 0.5}
        samples = [
            EngagementSample(
                session_id="s1",
                t=now,
                score=0.8,
                baseline=0.5,
                vocal_energy=0.3,
            )
        ]
        result = MemoryAgent._compute_time_of_day_pattern(now, samples, existing)
        expected = 0.5 * 0.7 + 0.8 * 0.3
        assert abs(result[hour] - expected) < 0.01

    def test_empty_samples_uses_default(self) -> None:
        now = _ts()
        result = MemoryAgent._compute_time_of_day_pattern(now, [], {})
        hour = now.strftime("%H")
        assert result[hour] == 0.5


class TestChildProfileComputation:
    @pytest.mark.asyncio
    async def test_computes_profile_from_redis(
        self, agent: MemoryAgent, redis_state: RedisState
    ) -> None:
        t0 = _ts()
        await redis_state.set_session_state(
            "sess_1", score="0.7", baseline="0.5", phase="ended"
        )
        for i in range(3):
            await redis_state.push_engagement(
                "sess_1",
                EngagementSample(
                    session_id="sess_1",
                    t=t0,
                    score=0.7 + i * 0.05,
                    baseline=0.5,
                    vocal_energy=0.3,
                ),
            )
        await redis_state.push_grade(
            "sess_1",
            GradeResult(
                session_id="sess_1",
                t=t0,
                concept_id="counting_1_5",
                item_id="i1",
                outcome=GradeOutcome.correct,
            ),
        )

        result = await agent.process_session("sess_1", "child_1")
        cp: ChildProfile = result["child_profile"]

        assert cp.child_id == "child_1"
        assert len(cp.modality_weights) == 5
        assert abs(sum(cp.modality_weights.values()) - 1.0) < 0.01
        assert cp.concept_mastery["counting_1_5"] == MasteryStatus.progressing
        assert cp.avg_session_depth_s >= 0
        assert cp.time_of_day_pattern is not None
        assert cp.total_xp == 10
        assert cp.streak_days == 1
        assert cp.last_session_date == datetime.now(timezone.utc).date().isoformat()
        assert cp.updated_at is not None


class TestDBPersistence:
    @pytest.mark.asyncio
    async def test_inserts_child_profile(
        self, agent: MemoryAgent, redis_state: RedisState, db_session: Session
    ) -> None:
        t0 = _ts()
        await redis_state.set_session_state("sess_1", baseline="0.5", phase="ended")
        await redis_state.push_engagement(
            "sess_1",
            EngagementSample(
                session_id="sess_1",
                t=t0,
                score=0.7,
                baseline=0.5,
                vocal_energy=0.3,
            ),
        )
        await redis_state.push_grade(
            "sess_1",
            GradeResult(
                session_id="sess_1",
                t=t0,
                concept_id="counting_1_5",
                item_id="i1",
                outcome=GradeOutcome.correct,
            ),
        )

        await agent.process_session("sess_1", "child_1")

        profile = (
            db_session.query(ChildProfileModel)
            .filter(ChildProfileModel.child_id == "child_1")
            .first()
        )
        assert profile is not None
        assert "counting_1_5" in profile.concept_mastery
        assert len(profile.modality_weights) == 5
        assert profile.total_xp == 10
        assert profile.streak_days == 1
        assert (
            profile.last_session_date == datetime.now(timezone.utc).date().isoformat()
        )

    @pytest.mark.asyncio
    async def test_inserts_session_record(
        self, agent: MemoryAgent, redis_state: RedisState, db_session: Session
    ) -> None:
        t0 = _ts()
        await redis_state.set_session_state("sess_r1", baseline="0.5", phase="ended")
        await redis_state.push_engagement(
            "sess_r1",
            EngagementSample(
                session_id="sess_r1",
                t=t0,
                score=0.7,
                baseline=0.5,
                vocal_energy=0.3,
            ),
        )

        await agent.process_session("sess_r1", "child_r1")

        record = (
            db_session.query(SessionRecordModel)
            .filter(SessionRecordModel.session_id == "sess_r1")
            .first()
        )
        assert record is not None
        assert record.child_id == "child_r1"
        assert record.baseline == 0.5
        assert len(record.engagement_timeseries) == 1

    @pytest.mark.asyncio
    async def test_upserts_existing_profile(
        self, agent: MemoryAgent, redis_state: RedisState, db_session: Session
    ) -> None:
        t_start = _ts(-120)
        t_end = _ts()
        await redis_state.set_session_state("sess_u1", phase="ended")
        await redis_state.push_engagement(
            "sess_u1",
            EngagementSample(
                session_id="sess_u1",
                t=t_start,
                score=0.7,
                baseline=0.5,
                vocal_energy=0.3,
            ),
        )
        await redis_state.push_engagement(
            "sess_u1",
            EngagementSample(
                session_id="sess_u1",
                t=t_end,
                score=0.8,
                baseline=0.5,
                vocal_energy=0.3,
            ),
        )
        await redis_state.push_grade(
            "sess_u1",
            GradeResult(
                session_id="sess_u1",
                t=t_end,
                concept_id="counting_1_5",
                item_id="i1",
                outcome=GradeOutcome.correct,
            ),
        )

        await agent.process_session("sess_u1", "child_u1")

        await redis_state.push_engagement(
            "sess_u2",
            EngagementSample(
                session_id="sess_u2",
                t=t_start,
                score=0.9,
                baseline=0.5,
                vocal_energy=0.4,
            ),
        )
        await redis_state.push_engagement(
            "sess_u2",
            EngagementSample(
                session_id="sess_u2",
                t=t_end,
                score=0.95,
                baseline=0.5,
                vocal_energy=0.4,
            ),
        )
        await redis_state.push_grade(
            "sess_u2",
            GradeResult(
                session_id="sess_u2",
                t=t_end,
                concept_id="shape_recognition",
                item_id="i2",
                outcome=GradeOutcome.correct,
            ),
        )

        await agent.process_session("sess_u2", "child_u1")

        profiles = (
            db_session.query(ChildProfileModel)
            .filter(ChildProfileModel.child_id == "child_u1")
            .all()
        )
        assert len(profiles) == 1
        profile = profiles[0]
        assert "shape_recognition" in profile.concept_mastery
        assert profile.avg_session_depth_s > 0
        assert profile.total_xp == 20
        assert profile.streak_days == 1

    @pytest.mark.asyncio
    async def test_inserts_teacher_summary_and_parent_update(
        self, agent: MemoryAgent, redis_state: RedisState, db_session: Session
    ) -> None:
        t0 = _ts()
        await redis_state.set_session_state("sess_s1", phase="ended")
        await redis_state.push_engagement(
            "sess_s1",
            EngagementSample(
                session_id="sess_s1",
                t=t0,
                score=0.7,
                baseline=0.5,
                vocal_energy=0.3,
            ),
        )

        result = await agent.process_session("sess_s1", "child_s1")

        ts: TeacherSummary = result["teacher_summary"]
        pu: ParentUpdate = result["parent_update"]
        assert isinstance(ts, TeacherSummary)
        assert isinstance(pu, ParentUpdate)
        assert "one-to-one correspondence" in ts.text
        assert "counting" in pu.text

        ts_row = (
            db_session.query(TeacherSummaryModel)
            .filter(TeacherSummaryModel.session_id == "sess_s1")
            .first()
        )
        assert ts_row is not None
        assert ts_row.child_id == "child_s1"
        assert ts_row.text is not None

        pu_row = (
            db_session.query(ParentUpdateModel)
            .filter(ParentUpdateModel.session_id == "sess_s1")
            .first()
        )
        assert pu_row is not None
        assert pu_row.child_id == "child_s1"
        assert pu_row.text is not None
