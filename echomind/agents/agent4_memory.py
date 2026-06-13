from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from echomind.db.base import (
    ChildProfileModel,
    ParentUpdateModel,
    SessionRecordModel,
    TeacherSummaryModel,
)
from echomind.db.redis_state import RedisState
from echomind.llm.router import LLMRouter, LLMTask
from echomind.schemas.enums import GradeOutcome, MasteryStatus
from echomind.schemas.models import (
    ChildProfile,
    GradeResult,
    InterventionRecord,
    ParentUpdate,
    SessionRecord,
    TeacherSummary,
)


class MemoryAgent:
    def __init__(
        self,
        redis_state: RedisState,
        db_session: Session,
        llm_router: LLMRouter | None = None,
    ) -> None:
        self.redis_state = redis_state
        self.db_session = db_session
        self.llm_router = llm_router or LLMRouter()

    async def process_session(self, session_id: str, child_id: str) -> dict[str, Any]:
        state = await self.redis_state.get_session_state(session_id)
        engagement_log = await self.redis_state.get_engagement_log(session_id)
        intervention_log = await self.redis_state.get_intervention_log(session_id)
        concept_log = await self.redis_state.get_concept_log(session_id)
        grade_log = await self.redis_state.get_grade_log(session_id)

        if not engagement_log:
            started_at = datetime.now(timezone.utc)
            ended_at = datetime.now(timezone.utc)
        else:
            started_at = engagement_log[0].t
            ended_at = engagement_log[-1].t

        baseline = float(state.get("baseline", 0.0)) if state else 0.0

        session_record = SessionRecord(
            session_id=session_id,
            child_id=child_id,
            started_at=started_at,
            ended_at=ended_at,
            baseline=baseline,
            engagement_timeseries=list(engagement_log),
            intervention_log=list(intervention_log),
            concept_log=list(concept_log),
            grade_results=list(grade_log),
        )

        existing_profile = (
            self.db_session.query(ChildProfileModel)
            .filter(ChildProfileModel.child_id == child_id)
            .first()
        )

        new_profile = self._compute_child_profile(
            child_id=child_id,
            session_record=session_record,
            existing=existing_profile,
        )

        self._upsert_profile(existing_profile, new_profile)
        self._insert_session_record(session_record)

        teacher_summary = self._generate_teacher_summary(
            session_id, child_id, session_record
        )
        parent_update = self._generate_parent_update(
            session_id, child_id, session_record
        )

        self._insert_summaries(session_id, child_id, teacher_summary, parent_update)

        self.db_session.commit()

        return {
            "session_record": session_record,
            "child_profile": new_profile,
            "teacher_summary": teacher_summary,
            "parent_update": parent_update,
        }

    def _upsert_profile(
        self,
        existing: ChildProfileModel | None,
        new_profile: ChildProfile,
    ) -> None:
        if existing:
            existing.modality_weights = new_profile.modality_weights
            existing.concept_mastery = {
                k: v.value if isinstance(v, MasteryStatus) else v
                for k, v in new_profile.concept_mastery.items()
            }
            existing.avg_session_depth_s = new_profile.avg_session_depth_s
            existing.time_of_day_pattern = new_profile.time_of_day_pattern
            existing.total_xp = new_profile.total_xp
            existing.streak_days = new_profile.streak_days
            existing.last_session_date = new_profile.last_session_date
            existing.updated_at = new_profile.updated_at
        else:
            model = ChildProfileModel(
                child_id=new_profile.child_id,
                modality_weights=new_profile.modality_weights,
                concept_mastery={
                    k: v.value if isinstance(v, MasteryStatus) else v
                    for k, v in new_profile.concept_mastery.items()
                },
                avg_session_depth_s=new_profile.avg_session_depth_s,
                time_of_day_pattern=new_profile.time_of_day_pattern,
                total_xp=new_profile.total_xp,
                streak_days=new_profile.streak_days,
                last_session_date=new_profile.last_session_date,
                updated_at=new_profile.updated_at,
            )
            self.db_session.add(model)

    def _insert_session_record(self, record: SessionRecord) -> None:
        model = SessionRecordModel(
            session_id=record.session_id,
            child_id=record.child_id,
            started_at=record.started_at,
            ended_at=record.ended_at,
            baseline=record.baseline,
            engagement_timeseries=[
                s.model_dump(mode="json") for s in record.engagement_timeseries
            ],
            intervention_log=[
                r.model_dump(mode="json") for r in record.intervention_log
            ],
            concept_log=[e.model_dump(mode="json") for e in record.concept_log],
            grade_results=[g.model_dump(mode="json") for g in record.grade_results],
        )
        self.db_session.add(model)

    def _insert_summaries(
        self,
        session_id: str,
        child_id: str,
        teacher_summary: TeacherSummary,
        parent_update: ParentUpdate,
    ) -> None:
        ts = TeacherSummaryModel(
            session_id=session_id,
            child_id=child_id,
            text=teacher_summary.text,
            elof_mappings=[
                m.model_dump(mode="json") for m in teacher_summary.elof_mappings
            ],
            generated_at=teacher_summary.generated_at,
        )
        self.db_session.add(ts)

        pu = ParentUpdateModel(
            session_id=session_id,
            child_id=child_id,
            text=parent_update.text,
            generated_at=parent_update.generated_at,
        )
        self.db_session.add(pu)

    def _compute_child_profile(
        self,
        child_id: str,
        session_record: SessionRecord,
        existing: ChildProfileModel | None,
    ) -> ChildProfile:
        now = datetime.now(timezone.utc)

        existing_weights = dict(existing.modality_weights) if existing else {}
        modality_weights = self._compute_modality_weights(
            session_record.intervention_log,
            existing_weights,
        )

        existing_mastery = dict(existing.concept_mastery) if existing else {}
        concept_mastery = self._compute_concept_mastery(
            session_record.grade_results,
            existing_mastery,
        )

        session_duration_s = (
            session_record.ended_at - session_record.started_at
        ).total_seconds()
        session_duration_s = max(session_duration_s, 0.0)

        if existing and existing.avg_session_depth_s > 0:
            avg_session_depth_s = (
                existing.avg_session_depth_s * 0.7 + session_duration_s * 0.3
            )
        else:
            avg_session_depth_s = session_duration_s

        existing_tod = dict(existing.time_of_day_pattern) if existing else {}
        tod_pattern = self._compute_time_of_day_pattern(
            session_record.started_at,
            session_record.engagement_timeseries,
            existing_tod,
        )

        session_xp = sum(
            10
            for g in session_record.grade_results
            if g.outcome == GradeOutcome.correct
        )
        existing_mastered = {
            k
            for k, v in (existing.concept_mastery if existing else {}).items()
            if (
                v == MasteryStatus.mastered.value
                if isinstance(v, str)
                else v == MasteryStatus.mastered
            )
        }
        newly_mastered = {
            k for k, v in concept_mastery.items()
            if v == MasteryStatus.mastered and k not in existing_mastered
        }
        mastery_bonuses = len(newly_mastered) * 50
        session_xp += mastery_bonuses
        total_xp = (existing.total_xp if existing else 0) + session_xp

        today_str = now.date().isoformat()
        last_date_str = existing.last_session_date if existing else None

        if last_date_str is None:
            streak_days = 1
        else:
            last_date = date.fromisoformat(last_date_str)
            today = date.fromisoformat(today_str)
            delta = (today - last_date).days
            if delta == 0:
                streak_days = existing.streak_days if existing else 1
            elif delta == 1:
                streak_days = (existing.streak_days if existing else 0) + 1
            else:
                streak_days = 1

        return ChildProfile(
            child_id=child_id,
            modality_weights=modality_weights,
            concept_mastery=concept_mastery,
            avg_session_depth_s=avg_session_depth_s,
            time_of_day_pattern=tod_pattern,
            total_xp=total_xp,
            streak_days=streak_days,
            last_session_date=now.date().isoformat(),
            updated_at=now,
        )

    @staticmethod
    def _compute_modality_weights(
        interventions: list[InterventionRecord],
        existing_weights: dict[str, float],
    ) -> dict[str, float]:
        channels = [
            "rhythm_led",
            "character_led",
            "color_flood",
            "quiet_reset",
            "novelty_drop",
        ]
        weights = {ch: existing_weights.get(ch, 0.5) for ch in channels}

        for intervention in interventions:
            ch = intervention.channel.value
            if ch not in weights:
                continue
            if intervention.recovered is True:
                weights[ch] = min(weights[ch] + 0.05, 1.0)
            elif intervention.recovered is False:
                weights[ch] = max(weights[ch] - 0.05, 0.0)

        total = sum(weights.values())
        if total > 0:
            weights = {k: v / total for k, v in weights.items()}
        return weights

    @staticmethod
    def _compute_concept_mastery(
        grade_results: list[GradeResult],
        existing_mastery: dict[str, Any],
    ) -> dict[str, MasteryStatus]:
        def to_mastery(v: Any) -> MasteryStatus:
            if isinstance(v, MasteryStatus):
                return v
            if isinstance(v, str):
                return MasteryStatus(v)
            return MasteryStatus.not_started

        mastery = {k: to_mastery(v) for k, v in existing_mastery.items()}

        concept_outcomes: dict[str, list[GradeOutcome]] = defaultdict(list)
        for result in grade_results:
            concept_outcomes[result.concept_id].append(result.outcome)

        for concept_id, outcomes in concept_outcomes.items():
            correct = sum(1 for o in outcomes if o == GradeOutcome.correct)
            incorrect = sum(1 for o in outcomes if o == GradeOutcome.incorrect)
            total = len(outcomes)

            if total == 0:
                continue

            current = mastery.get(concept_id, MasteryStatus.not_started)

            if current == MasteryStatus.mastered:
                if incorrect > correct:
                    mastery[concept_id] = MasteryStatus.needs_revisit
                continue

            if correct >= 3:
                mastery[concept_id] = MasteryStatus.mastered
            elif correct > 0 and incorrect == 0:
                mastery[concept_id] = MasteryStatus.progressing
            elif correct > 0 and incorrect > 0:
                if correct >= incorrect:
                    mastery[concept_id] = MasteryStatus.progressing
                else:
                    mastery[concept_id] = MasteryStatus.needs_revisit
            elif incorrect > 0:
                mastery[concept_id] = MasteryStatus.needs_revisit

        return mastery

    @staticmethod
    def _compute_time_of_day_pattern(
        started_at: datetime,
        engagement_samples: list[Any],
        existing_pattern: dict[str, float],
    ) -> dict[str, float]:
        hour_key = started_at.strftime("%H")
        if engagement_samples:
            avg_engagement = sum(s.score for s in engagement_samples) / len(
                engagement_samples
            )
        else:
            avg_engagement = 0.5

        if hour_key in existing_pattern:
            existing_pattern[hour_key] = (
                existing_pattern[hour_key] * 0.7 + avg_engagement * 0.3
            )
        else:
            existing_pattern[hour_key] = avg_engagement

        return existing_pattern

    def _generate_teacher_summary(
        self,
        session_id: str,
        child_id: str,
        session_record: SessionRecord,
    ) -> TeacherSummary:
        duration = (session_record.ended_at - session_record.started_at).total_seconds()
        concept_ids = {g.concept_id for g in session_record.grade_results}

        messages = [
            {
                "role": "user",
                "content": (
                    f"Generate a teacher summary for child {child_id} "
                    f"in session {session_id}. "
                    f"Session duration: {duration:.0f}s, "
                    f"baseline engagement: {session_record.baseline:.2f}. "
                    f"Interventions fired: {len(session_record.intervention_log)}. "
                    f"Concepts covered: {len(concept_ids)}. "
                    f"Grades: {len(session_record.grade_results)}."
                ),
            }
        ]
        response = self.llm_router.complete(
            task=LLMTask.TEACHER_SUMMARY,
            messages=messages,
            response_model=TeacherSummary,
        )
        if response.parsed is not None and isinstance(response.parsed, TeacherSummary):
            return response.parsed
        return TeacherSummary(
            session_id=session_id,
            child_id=child_id,
            text=response.text or "Summary generation failed.",
            generated_at=datetime.now(timezone.utc),
        )

    def _generate_parent_update(
        self,
        session_id: str,
        child_id: str,
        session_record: SessionRecord,
    ) -> ParentUpdate:
        duration = (session_record.ended_at - session_record.started_at).total_seconds()
        concept_ids = {g.concept_id for g in session_record.grade_results}

        messages = [
            {
                "role": "user",
                "content": (
                    f"Generate a warm parent update for child {child_id} "
                    f"in session {session_id}. "
                    f"Session duration: {duration:.0f}s. "
                    f"Concepts covered: {len(concept_ids)}. "
                    f"Write in warm, jargon-free language."
                ),
            }
        ]
        response = self.llm_router.complete(
            task=LLMTask.PARENT_UPDATE,
            messages=messages,
            response_model=ParentUpdate,
        )
        if response.parsed is not None and isinstance(response.parsed, ParentUpdate):
            return response.parsed
        return ParentUpdate(
            session_id=session_id,
            child_id=child_id,
            text=response.text or "Parent update generation failed.",
            generated_at=datetime.now(timezone.utc),
        )
