from __future__ import annotations

from datetime import datetime, timezone

from echomind.data.concept_graph import select_zpd
from echomind.db.redis_state import RedisState
from echomind.llm import LLMRouter, LLMTask
from echomind.schemas import (
    ChildProfile,
    ConceptLogEntry,
    ConceptQueue,
    GradeOutcome,
    GradeResult,
)


class CurriculumAgent:
    MASTERY_THRESHOLD = 2
    FAILURE_THRESHOLD = 2
    RECENT_WINDOW = 3

    def __init__(
        self,
        redis_state: RedisState,
        llm_router: LLMRouter | None = None,
    ) -> None:
        self.redis_state = redis_state
        self.llm_router = llm_router or LLMRouter()

    async def start_session(
        self, session_id: str, profile: ChildProfile
    ) -> ConceptQueue:
        nodes = select_zpd(profile.concept_mastery, k=3)
        queue = ConceptQueue(
            session_id=session_id,
            queue=list(nodes),
            current=nodes[0] if nodes else None,
            deferred=[],
        )
        llm_resp = self.llm_router.complete(
            task=LLMTask.CONCEPT_SEQUENCING,
            messages=[
                {
                    "role": "user",
                    "content": (
                        f"Sequence concepts for child profile. "
                        f"ZPD candidates: {nodes}. "
                        f"Mastery: {profile.model_dump_json()}"
                    ),
                }
            ],
            response_model=ConceptQueue,
        )
        if llm_resp.parsed is not None:
            p = llm_resp.parsed
            if isinstance(p, ConceptQueue) and p.queue:
                queue.queue = p.queue
                queue.current = p.queue[0]

        await self.redis_state.set_concept_queue(session_id, queue)
        return queue

    async def log_grade(self, grade: GradeResult) -> ConceptLogEntry:
        entry = ConceptLogEntry(
            session_id=grade.session_id,
            t=grade.t,
            concept_id=grade.concept_id,
            item_id=grade.item_id,
            outcome=grade.outcome,
            disengagement_flagged=False,
        )
        await self.redis_state.push_concept_log(grade.session_id, entry)
        return entry

    async def check_and_advance(self, session_id: str) -> ConceptQueue | None:
        queue = await self.redis_state.get_concept_queue(session_id)
        if queue is None or queue.current is None:
            return queue

        grades = await self.redis_state.get_grade_log(session_id)
        concept_grades = [g for g in grades if g.concept_id == queue.current]
        if not concept_grades:
            return queue

        recent = concept_grades[-self.RECENT_WINDOW :]
        correct_count = sum(1 for g in recent if g.outcome == GradeOutcome.correct)
        recent_incorrect = sum(1 for g in recent if g.outcome == GradeOutcome.incorrect)

        if correct_count >= self.MASTERY_THRESHOLD:
            return await self._advance(session_id, queue)
        if recent_incorrect >= self.FAILURE_THRESHOLD:
            return await self._defer_and_resequence(session_id, queue)

        return queue

    async def check_zone_miss_rate(self, session_id: str) -> ConceptQueue | None:
        raw_redis = getattr(self.redis_state, "_redis", self.redis_state.redis)
        entries = await raw_redis.lrange(f"session:{session_id}:zone_miss_log", -2, -1)
        if len(entries) < 2:
            return None

        import json

        parsed = [json.loads(entry) for entry in entries]
        if not all(p.get("miss_rate", 0) > 0.6 for p in parsed):
            return None

        def entry_concept(entry: dict) -> str | None:
            return entry.get("concept") or entry.get("concept_id")

        concept = entry_concept(parsed[-1])
        if not concept or not all(entry_concept(p) == concept for p in parsed):
            return None

        queue = await self.redis_state.get_concept_queue(session_id)
        if queue is None:
            return None
        if queue.current != concept:
            queue.current = concept
        return await self._defer_and_resequence(session_id, queue)

    async def handle_disengagement(
        self, session_id: str, concept_id: str
    ) -> ConceptLogEntry:
        now = datetime.now(timezone.utc)
        entry = ConceptLogEntry(
            session_id=session_id,
            t=now,
            concept_id=concept_id,
            item_id=None,
            outcome=None,
            disengagement_flagged=True,
        )
        await self.redis_state.push_concept_log(session_id, entry)

        grades = await self.redis_state.get_grade_log(session_id)
        recent_incorrect = sum(
            1
            for g in grades
            if g.concept_id == concept_id and g.outcome == GradeOutcome.incorrect
        )
        if recent_incorrect >= self.FAILURE_THRESHOLD:
            queue = await self.redis_state.get_concept_queue(session_id)
            if queue is not None:
                await self._defer_and_resequence(session_id, queue)

        return entry

    async def _advance(self, session_id: str, queue: ConceptQueue) -> ConceptQueue:
        if queue.queue and queue.current == queue.queue[0]:
            queue.queue.pop(0)
        queue.current = queue.queue[0] if queue.queue else None
        await self.redis_state.set_concept_queue(session_id, queue)
        return queue

    async def _defer_and_resequence(
        self, session_id: str, queue: ConceptQueue
    ) -> ConceptQueue:
        current = queue.current
        if current is not None and current not in queue.deferred:
            queue.deferred.append(current)
        if queue.queue and current == queue.queue[0]:
            queue.queue.pop(0)
        elif current is not None and current in queue.queue:
            queue.queue.remove(current)
        queue.current = queue.queue[0] if queue.queue else current

        llm_resp = self.llm_router.complete(
            task=LLMTask.CONCEPT_SEQUENCING,
            messages=[
                {
                    "role": "user",
                    "content": (
                        f"Resequence after deferring '{current}'. "
                        f"Remaining queue: {queue.queue}. "
                        f"Deferred: {queue.deferred}."
                    ),
                }
            ],
            response_model=ConceptQueue,
        )
        if llm_resp.parsed is not None:
            p = llm_resp.parsed
            if isinstance(p, ConceptQueue):
                if p.queue:
                    queue.queue = p.queue
                if p.deferred:
                    queue.deferred = list(set(queue.deferred + p.deferred))
                queue.current = queue.queue[0] if queue.queue else queue.current

        await self.redis_state.set_concept_queue(session_id, queue)
        return queue
