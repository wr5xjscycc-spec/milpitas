from __future__ import annotations

import asyncio
import json
import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

import orjson

from echomind.agents.agent1_sensor import SensorAgent
from echomind.agents.agent2_intervention import (
    RECOVERY_WINDOW_S,
    InterventionAgent,
)
from echomind.agents.agent3_curriculum import CurriculumAgent
from echomind.agents.agent5_screen import ScreenMonitorAgent
from echomind.data.concept_graph import load_concept_graph
from echomind.db.redis_state import RedisState
from echomind.gamification.engine import GamificationEngine
from echomind.graph.graph import GraphAction, build_graph
from echomind.schemas.enums import InterventionTrigger, ModalityChannel
from echomind.schemas.models import (
    EngagementSample,
    GradeResult,
    InterventionRecord,
    ModalityShift,
    ParentUpdate,
    SignalFrame,
    TeacherSummary,
)

_TICK_INTERVAL_S = 3.0


class SessionRuntime:
    def __init__(
        self,
        redis: Any,
        db_session_factory: Callable[[], Any],
        llm_router: Any,
        *,
        clock: Callable[[], datetime] | None = None,
        baseline_duration_s: float = 90.0,
        gamification: GamificationEngine | None = None,
    ):
        self._redis = redis
        self._db_factory = db_session_factory
        self._llm_router = llm_router
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._baseline_duration_s = baseline_duration_s
        self._graph = build_graph(llm_router, redis, db_session_factory)
        self._gamification = gamification or GamificationEngine(redis)
        self._screen_monitor = ScreenMonitorAgent(redis)

    @property
    def redis(self) -> Any:
        return self._redis

    async def start_session(self, child_id: str) -> str:
        session_id = str(uuid.uuid4())
        rs = RedisState(self._redis)

        await rs.set_session_state(session_id, phase="baseline")
        await self._redis.set(f"session:{session_id}:child_id", child_id)

        # Pre-compute the initial concept sequence via the curriculum agent (Agent 3).
        # This is a best-effort warm-up: the frontend drives concept selection from its
        # own curriculum, so a slow/unavailable LLM must not block (or hang) session
        # creation. Bound it tightly and continue on timeout/error.
        try:
            await asyncio.wait_for(
                self._graph.ainvoke(
                    {
                        "session_id": session_id,
                        "child_id": child_id,
                        "action": GraphAction.INITIAL_SEQUENCE,
                        "concept_queue": None,
                        "teacher_summary": None,
                        "parent_update": None,
                        "error": None,
                    },
                    {"configurable": {"thread_id": session_id}},
                ),
                timeout=8.0,
            )
        except Exception:
            # Non-fatal: the session is already registered above.
            pass

        return session_id

    async def ingest_signal(
        self,
        session_id: str,
        frame: SignalFrame,
    ) -> EngagementSample | None:
        rs = RedisState(self._redis)
        now = self._clock()

        await self._redis.rpush(
            f"session:{session_id}:inbox",
            frame.model_dump_json(),
        )

        state = await rs.get_session_state(session_id)
        if state is None:
            return None

        last_tick_s = state.get("last_tick_at")
        last_tick = datetime.fromisoformat(last_tick_s) if last_tick_s else None

        if (
            last_tick is not None
            and (now - last_tick).total_seconds() < _TICK_INTERVAL_S
        ):
            return None

        sample = await self._process_agent1_tick(session_id, now, rs)
        if sample is None:
            return None

        raw_cid = await self._redis.get(f"session:{session_id}:child_id")
        if raw_cid is not None:
            child_id = raw_cid.decode() if isinstance(raw_cid, bytes) else raw_cid
            await self._gamification.on_engagement_sample(session_id, child_id, sample)

        shift = await self._process_agent2(session_id, sample, rs)
        if shift is not None:
            await rs.publish_modality_shift(session_id, shift)

        return sample

    async def process_screen_frame(self, session_id: str, frame: "ScreenFrame") -> "ScreenSample":
        from echomind.schemas.models import ScreenFrame, ScreenSample
        sample = await self._screen_monitor.process_frame(frame)
        raw_cid = await self._redis.get(f"session:{session_id}:child_id")
        if raw_cid is not None:
            child_id = raw_cid.decode() if isinstance(raw_cid, bytes) else raw_cid
            await self._gamification.on_screen_sample(session_id, child_id, sample)
        rs = RedisState(self._redis)
        curriculum = CurriculumAgent(rs, self._llm_router)
        await curriculum.check_zone_miss_rate(session_id)
        return sample

    async def submit_grade(self, session_id: str, grade: GradeResult) -> None:
        rs = RedisState(self._redis)
        curriculum = CurriculumAgent(rs, self._llm_router)

        await curriculum.log_grade(grade)
        await rs.push_grade(session_id, grade)
        await curriculum.check_and_advance(session_id)

        raw_cid = await self._redis.get(f"session:{session_id}:child_id")
        if raw_cid is not None:
            child_id = raw_cid.decode() if isinstance(raw_cid, bytes) else raw_cid
            nodes = load_concept_graph()
            node_map = {n.id: n for n in nodes}
            node = node_map.get(grade.concept_id)
            concept_depth = len(node.prerequisites) if node else 0
            await self._gamification.on_grade(
                session_id, child_id, grade, concept_depth
            )

    async def end_session(
        self,
        session_id: str,
    ) -> tuple[TeacherSummary, ParentUpdate]:
        rs = RedisState(self._redis)
        await rs.set_session_state(session_id, phase="ended")

        raw_cid = await self._redis.get(f"session:{session_id}:child_id")
        child_id = raw_cid.decode() if raw_cid else "unknown"

        await self._gamification.flush_session(session_id, child_id)

        result = await self._graph.ainvoke(
            {
                "session_id": session_id,
                "child_id": child_id,
                "action": GraphAction.END_SESSION,
                "concept_queue": None,
                "teacher_summary": None,
                "parent_update": None,
                "error": None,
            },
            {"configurable": {"thread_id": session_id}},
        )

        ts = result.get("teacher_summary")
        pu = result.get("parent_update")
        if ts is None or pu is None:
            raise RuntimeError(
                f"end_session graph did not return summaries for {session_id}"
            )
        return ts, pu

    async def _process_agent1_tick(
        self,
        session_id: str,
        now: datetime,
        rs: RedisState,
    ) -> EngagementSample | None:
        inbox_count = await self._redis.llen(f"session:{session_id}:inbox")
        if inbox_count == 0:
            return None

        raw_inbox = await self._redis.lrange(
            f"session:{session_id}:inbox", 0, inbox_count - 1
        )
        await self._redis.delete(f"session:{session_id}:inbox")

        inbox_frames = [SignalFrame.model_validate_json(f) for f in raw_inbox]
        if not inbox_frames:
            return None

        frame_jsons = [f.model_dump_json() for f in inbox_frames]
        await self._redis.rpush(f"session:{session_id}:frames", *frame_jsons)

        all_raw = await self._redis.lrange(f"session:{session_id}:frames", 0, -1)
        all_frames = [SignalFrame.model_validate_json(f) for f in all_raw]

        sensor = SensorAgent(rs, baseline_duration_s=self._baseline_duration_s)
        await self._restore_agent1(sensor, session_id)

        for f in all_frames:
            sensor.ingest(f)

        sample = await sensor.tick(now)

        await self._save_agent1(sensor, session_id, now)

        await self._redis.hset(
            f"session:{session_id}:state",
            "last_tick_at",
            now.isoformat(),
        )

        return sample

    async def _restore_agent1(self, sensor: SensorAgent, session_id: str) -> None:
        raw = await self._redis.hgetall(f"session:{session_id}:agent1")
        if not raw:
            return
        state = _decode_hash(raw)

        if state.get("baseline_complete") == "true":
            sensor._baseline_complete = True
            sensor._baseline_value = float(state.get("baseline_value", 0.5))
        if "baseline_start" in state and state["baseline_start"]:
            sensor._baseline_start = datetime.fromisoformat(state["baseline_start"])
        if "baseline_rms" in state and state["baseline_rms"]:
            sensor._baseline_rms = json.loads(state["baseline_rms"])
        if "baseline_vad" in state and state["baseline_vad"]:
            sensor._baseline_vad = json.loads(state["baseline_vad"])
        if "last_tick" in state and state["last_tick"]:
            sensor._last_tick = datetime.fromisoformat(state["last_tick"])

    async def _save_agent1(
        self,
        sensor: SensorAgent,
        session_id: str,
        now: datetime,
    ) -> None:
        updates = {
            "baseline_complete": ("true" if sensor._baseline_complete else "false"),
            "baseline_value": str(sensor._baseline_value),
            "baseline_rms": json.dumps(sensor._baseline_rms),
            "baseline_vad": json.dumps(sensor._baseline_vad),
            "last_tick": now.isoformat(),
        }
        if sensor._baseline_start is not None:
            updates["baseline_start"] = sensor._baseline_start.isoformat()
        await self._redis.hset(
            f"session:{session_id}:agent1",
            mapping=updates,
        )

    async def _process_agent2(
        self,
        session_id: str,
        sample: EngagementSample,
        rs: RedisState,
    ) -> ModalityShift | None:
        agent = InterventionAgent(rs, self._llm_router)
        await self._restore_agent2(agent, session_id, sample, rs)

        shift = await agent.evaluate(sample)

        await self._save_agent2(agent, session_id, rs)

        if agent._pending_recovery is not None:
            pr = agent._pending_recovery
            await self._redis.set(
                f"session:{session_id}:pending_recovery",
                orjson.dumps(
                    {
                        "t": pr.t.isoformat(),
                        "channel": pr.channel.value,
                        "intensity": pr.intensity,
                        "triggered_by": pr.triggered_by.value,
                        "engagement_before": pr.engagement_before,
                        "recovered": pr.recovered,
                        "recovery_time_s": pr.recovery_time_s,
                    }
                ).decode(),
            )
        else:
            await self._redis.delete(f"session:{session_id}:pending_recovery")

        return shift

    async def _restore_agent2(
        self,
        agent: InterventionAgent,
        session_id: str,
        sample: EngagementSample,
        rs: RedisState,
    ) -> None:
        raw = await self._redis.hgetall(f"session:{session_id}:agent2")
        if raw:
            state = _decode_hash(raw)
            if "last_intervention_t" in state and state["last_intervention_t"]:
                agent._last_intervention_t = datetime.fromisoformat(
                    state["last_intervention_t"]
                )
            if "failed_channels" in state and state["failed_channels"]:
                agent._failed_channels = {
                    ModalityChannel(c) for c in json.loads(state["failed_channels"])
                }

        engagement_log = await rs.get_engagement_log(session_id)
        agent._history = list(engagement_log)

        pending_raw = await self._redis.get(f"session:{session_id}:pending_recovery")
        if pending_raw:
            pending = orjson.loads(pending_raw)
            if pending.get("recovered") is None:
                elapsed = (
                    sample.t - datetime.fromisoformat(pending["t"])
                ).total_seconds()
                if elapsed < RECOVERY_WINDOW_S:
                    record = InterventionRecord(
                        session_id=session_id,
                        t=datetime.fromisoformat(pending["t"]),
                        channel=ModalityChannel(pending["channel"]),
                        intensity=pending["intensity"],
                        triggered_by=InterventionTrigger(pending["triggered_by"]),
                        engagement_before=pending["engagement_before"],
                        recovered=None,
                    )
                    agent._pending_recovery = record

    async def _save_agent2(
        self,
        agent: InterventionAgent,
        session_id: str,
        rs: RedisState,
    ) -> None:
        updates = {}
        if agent._last_intervention_t is not None:
            updates["last_intervention_t"] = agent._last_intervention_t.isoformat()
        if agent._failed_channels:
            updates["failed_channels"] = json.dumps(
                [c.value for c in agent._failed_channels]
            )
        if updates:
            await self._redis.hset(
                f"session:{session_id}:agent2",
                mapping=updates,
            )


def _decode_hash(raw: dict[bytes, bytes]) -> dict[str, str]:
    return {
        k.decode() if isinstance(k, bytes) else k: (
            v.decode() if isinstance(v, bytes) else v
        )
        for k, v in raw.items()
    }
