from __future__ import annotations

from datetime import datetime
from typing import Any

import orjson
from redis.asyncio import Redis

from echomind.schemas.models import (
    ConceptLogEntry,
    ConceptQueue,
    EngagementSample,
    GradeResult,
    InterventionRecord,
    ModalityShift,
)

_SESSION_STATE_FIELDS = {
    "score",
    "baseline",
    "phase",
    "current_concept",
    "last_intervention_t",
    "cooldown_until",
}


def _key(session_id: str, suffix: str) -> str:
    return f"session:{session_id}:{suffix}"


def _dump(obj: Any) -> str:
    return orjson.dumps(obj, default=_json_default).decode()


def _json_default(obj: Any) -> str:
    if isinstance(obj, datetime):
        return obj.isoformat()
    if hasattr(obj, "model_dump_json"):
        return obj.model_dump_json()
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")


def _loads(data: str) -> Any:
    return orjson.loads(data)


class RedisState:
    def __init__(self, redis: Redis) -> None:
        self.redis = redis

    async def set_session_state(self, session_id: str, **fields: Any) -> None:
        sanitized = {k: v for k, v in fields.items() if k in _SESSION_STATE_FIELDS}
        if not sanitized:
            return
        await self.redis.hset(_key(session_id, "state"), mapping=sanitized)

    async def get_session_state(self, session_id: str) -> dict[str, Any] | None:
        data = await self.redis.hgetall(_key(session_id, "state"))
        if not data:
            return None
        return {
            k.decode() if isinstance(k, bytes) else k: v.decode()
            if isinstance(v, bytes)
            else v
            for k, v in data.items()
        }

    async def push_engagement(self, session_id: str, sample: EngagementSample) -> None:
        await self.redis.rpush(_key(session_id, "engagement"), sample.model_dump_json())

    async def get_engagement_log(self, session_id: str) -> list[EngagementSample]:
        items = await self.redis.lrange(_key(session_id, "engagement"), 0, -1)
        return [EngagementSample.model_validate(_loads(item)) for item in items]

    async def push_intervention(
        self, session_id: str, record: InterventionRecord
    ) -> None:
        await self.redis.rpush(
            _key(session_id, "interventions"), record.model_dump_json()
        )

    async def get_intervention_log(self, session_id: str) -> list[InterventionRecord]:
        items = await self.redis.lrange(_key(session_id, "interventions"), 0, -1)
        return [InterventionRecord.model_validate(_loads(item)) for item in items]

    async def push_concept_log(self, session_id: str, entry: ConceptLogEntry) -> None:
        await self.redis.rpush(_key(session_id, "concept_log"), entry.model_dump_json())

    async def get_concept_log(self, session_id: str) -> list[ConceptLogEntry]:
        items = await self.redis.lrange(_key(session_id, "concept_log"), 0, -1)
        return [ConceptLogEntry.model_validate(_loads(item)) for item in items]

    async def push_grade(self, session_id: str, result: GradeResult) -> None:
        await self.redis.rpush(_key(session_id, "grades"), result.model_dump_json())

    async def get_grade_log(self, session_id: str) -> list[GradeResult]:
        items = await self.redis.lrange(_key(session_id, "grades"), 0, -1)
        return [GradeResult.model_validate(_loads(item)) for item in items]

    async def set_concept_queue(self, session_id: str, queue: ConceptQueue) -> None:
        await self.redis.set(_key(session_id, "concept_queue"), queue.model_dump_json())

    async def get_concept_queue(self, session_id: str) -> ConceptQueue | None:
        raw = await self.redis.get(_key(session_id, "concept_queue"))
        if raw is None:
            return None
        return ConceptQueue.model_validate(_loads(raw))

    async def publish_modality_shift(
        self, session_id: str, shift: ModalityShift
    ) -> None:
        await self.redis.publish(
            f"session:{session_id}:modality", shift.model_dump_json()
        )
