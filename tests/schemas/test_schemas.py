from datetime import datetime, timezone

from echomind.schemas.enums import (
    Domain,
    GradeOutcome,
    InterventionTrigger,
    MasteryStatus,
    ModalityChannel,
)
from echomind.schemas.models import (
    ChildProfile,
    ConceptLogEntry,
    ConceptNode,
    ConceptQueue,
    ElofMapping,
    EngagementSample,
    GradeResult,
    InterventionRecord,
    ModalityShift,
    ParentUpdate,
    SessionRecord,
    SignalFrame,
    TeacherSummary,
    TouchEvent,
)


def now() -> datetime:
    return datetime.now(timezone.utc)


class TestEnums:
    def test_domain_values(self):
        assert Domain.math == "math"
        assert Domain.language_literacy == "language_literacy"
        assert Domain.approaches_to_learning == "approaches_to_learning"

    def test_modality_channel_values(self):
        assert ModalityChannel.rhythm_led == "rhythm_led"
        assert ModalityChannel.character_led == "character_led"
        assert ModalityChannel.color_flood == "color_flood"
        assert ModalityChannel.quiet_reset == "quiet_reset"
        assert ModalityChannel.novelty_drop == "novelty_drop"

    def test_intervention_trigger_values(self):
        assert InterventionTrigger.debounce == "debounce"
        assert InterventionTrigger.hard_floor == "hard_floor"

    def test_grade_outcome_values(self):
        assert GradeOutcome.correct == "correct"
        assert GradeOutcome.incorrect == "incorrect"
        assert GradeOutcome.skipped == "skipped"

    def test_mastery_status_values(self):
        assert MasteryStatus.not_started == "not_started"
        assert MasteryStatus.progressing == "progressing"
        assert MasteryStatus.mastered == "mastered"
        assert MasteryStatus.needs_revisit == "needs_revisit"


class TestTouchEvent:
    def test_round_trip(self):
        t = now()
        obj = TouchEvent(ts=t, x=0.5, y=0.3)
        dumped = obj.model_dump_json()
        restored = TouchEvent.model_validate_json(dumped)
        assert restored.ts == t
        assert restored.x == 0.5
        assert restored.y == 0.3

    def test_default_none(self):
        t = now()
        obj = TouchEvent(ts=t)
        assert obj.x is None
        assert obj.y is None


class TestSignalFrame:
    def test_round_trip(self):
        t = now()
        obj = SignalFrame(
            session_id="sess_1",
            t=t,
            vocal_energy_rms=0.42,
            vad_speech_prob=0.87,
            touch_events=[TouchEvent(ts=t, x=0.1, y=0.2)],
            prompt_shown_at=t,
        )
        dumped = obj.model_dump_json()
        restored = SignalFrame.model_validate_json(dumped)
        assert restored.session_id == "sess_1"
        assert restored.vocal_energy_rms == 0.42
        assert len(restored.touch_events) == 1


class TestEngagementSample:
    def test_round_trip(self):
        t = now()
        obj = EngagementSample(
            session_id="sess_1",
            t=t,
            score=0.75,
            baseline=0.5,
            vocal_energy=0.3,
            response_latency_ms=1200.0,
            tap_tempo_variance=0.1,
            is_baseline_phase=False,
        )
        dumped = obj.model_dump_json()
        restored = EngagementSample.model_validate_json(dumped)
        assert restored.score == 0.75
        assert restored.response_latency_ms == 1200.0
        assert restored.is_baseline_phase is False

    def test_baseline_phase_default(self):
        t = now()
        obj = EngagementSample(
            session_id="sess_1", t=t, score=0.5, baseline=0.5, vocal_energy=0.0
        )
        assert obj.is_baseline_phase is False
        assert obj.response_latency_ms is None


class TestModalityShift:
    def test_round_trip(self):
        t = now()
        obj = ModalityShift(
            session_id="sess_1",
            t=t,
            channel=ModalityChannel.rhythm_led,
            intensity=0.8,
            reason="score dropped below threshold",
            triggered_by=InterventionTrigger.debounce,
        )
        dumped = obj.model_dump_json()
        restored = ModalityShift.model_validate_json(dumped)
        assert restored.channel == ModalityChannel.rhythm_led
        assert restored.intensity == 0.8
        assert restored.triggered_by == InterventionTrigger.debounce


class TestInterventionRecord:
    def test_round_trip(self):
        t = now()
        obj = InterventionRecord(
            session_id="sess_1",
            t=t,
            channel=ModalityChannel.quiet_reset,
            intensity=0.6,
            triggered_by=InterventionTrigger.hard_floor,
            engagement_before=0.12,
            recovered=True,
            recovery_time_s=4.5,
            recovery_held_s=30.0,
        )
        dumped = obj.model_dump_json()
        restored = InterventionRecord.model_validate_json(dumped)
        assert restored.triggered_by == InterventionTrigger.hard_floor
        assert restored.recovered is True
        assert restored.recovery_time_s == 4.5

    def test_default_none(self):
        t = now()
        obj = InterventionRecord(
            session_id="sess_1",
            t=t,
            channel=ModalityChannel.color_flood,
            intensity=0.5,
            triggered_by=InterventionTrigger.debounce,
            engagement_before=0.3,
        )
        assert obj.recovered is None
        assert obj.recovery_time_s is None


class TestConceptNode:
    def test_round_trip(self):
        obj = ConceptNode(
            id="counting_1_5",
            domain=Domain.math,
            subdomain="counting",
            label="Counting 1–5",
            prerequisites=[],
            indicators=["counts up to 5 objects"],
            perseus_item_ids=["item_001", "item_002"],
        )
        dumped = obj.model_dump_json()
        restored = ConceptNode.model_validate_json(dumped)
        assert restored.id == "counting_1_5"
        assert restored.domain == Domain.math


class TestGradeResult:
    def test_round_trip(self):
        t = now()
        obj = GradeResult(
            session_id="sess_1",
            t=t,
            concept_id="counting_1_5",
            item_id="item_001",
            outcome=GradeOutcome.correct,
            latency_ms=3200,
        )
        dumped = obj.model_dump_json()
        restored = GradeResult.model_validate_json(dumped)
        assert restored.outcome == GradeOutcome.correct
        assert restored.latency_ms == 3200


class TestConceptQueue:
    def test_round_trip(self):
        obj = ConceptQueue(
            session_id="sess_1",
            queue=["counting_1_5", "shape_recognition"],
            current="counting_1_5",
            deferred=[],
        )
        dumped = obj.model_dump_json()
        restored = ConceptQueue.model_validate_json(dumped)
        assert len(restored.queue) == 2
        assert restored.current == "counting_1_5"

    def test_defaults(self):
        obj = ConceptQueue(session_id="sess_1")
        assert obj.queue == []
        assert obj.current is None
        assert obj.deferred == []


class TestConceptLogEntry:
    def test_round_trip(self):
        t = now()
        obj = ConceptLogEntry(
            session_id="sess_1",
            t=t,
            concept_id="counting_1_5",
            item_id="item_001",
            outcome=GradeOutcome.incorrect,
            disengagement_flagged=True,
        )
        dumped = obj.model_dump_json()
        restored = ConceptLogEntry.model_validate_json(dumped)
        assert restored.outcome == GradeOutcome.incorrect
        assert restored.disengagement_flagged is True


class TestChildProfile:
    def test_round_trip(self):
        t = now()
        obj = ChildProfile(
            child_id="child_001",
            modality_weights={"rhythm_led": 0.73, "character_led": 0.41},
            concept_mastery={"counting_1_5": MasteryStatus.mastered},
            avg_session_depth_s=840.0,
            time_of_day_pattern={"morning": 0.8, "afternoon": 0.6},
            updated_at=t,
            total_xp=250,
            streak_days=3,
            last_session_date="2026-06-13",
        )
        dumped = obj.model_dump_json()
        restored = ChildProfile.model_validate_json(dumped)
        assert restored.child_id == "child_001"
        assert restored.concept_mastery["counting_1_5"] == MasteryStatus.mastered
        assert restored.avg_session_depth_s == 840.0
        assert restored.total_xp == 250
        assert restored.streak_days == 3
        assert restored.last_session_date == "2026-06-13"


class TestSessionRecord:
    def test_round_trip(self):
        t = now()
        engagement = EngagementSample(
            session_id="sess_1", t=t, score=0.75, baseline=0.5, vocal_energy=0.3
        )
        obj = SessionRecord(
            session_id="sess_1",
            child_id="child_001",
            started_at=t,
            ended_at=t,
            baseline=0.5,
            engagement_timeseries=[engagement],
        )
        dumped = obj.model_dump_json()
        restored = SessionRecord.model_validate_json(dumped)
        assert restored.session_id == "sess_1"
        assert len(restored.engagement_timeseries) == 1
        assert restored.engagement_timeseries[0].score == 0.75


class TestElofMapping:
    def test_round_trip(self):
        obj = ElofMapping(
            domain=Domain.math,
            subdomain="counting",
            status=MasteryStatus.progressing,
        )
        dumped = obj.model_dump_json()
        restored = ElofMapping.model_validate_json(dumped)
        assert restored.domain == Domain.math
        assert restored.status == MasteryStatus.progressing


class TestTeacherSummary:
    def test_round_trip(self):
        t = now()
        obj = TeacherSummary(
            session_id="sess_1",
            child_id="child_001",
            text="Mateo showed strong engagement...",
            elof_mappings=[
                ElofMapping(
                    domain=Domain.math,
                    subdomain="counting",
                    status=MasteryStatus.progressing,
                )
            ],
            generated_at=t,
        )
        dumped = obj.model_dump_json()
        restored = TeacherSummary.model_validate_json(dumped)
        assert "Mateo" in restored.text
        assert len(restored.elof_mappings) == 1


class TestParentUpdate:
    def test_round_trip(self):
        t = now()
        obj = ParentUpdate(
            session_id="sess_1",
            child_id="child_001",
            text="Mateo had a great session today!",
            generated_at=t,
        )
        dumped = obj.model_dump_json()
        restored = ParentUpdate.model_validate_json(dumped)
        assert "great session" in restored.text
