from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional, TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from echomind.agents.agent3_curriculum import CurriculumAgent
from echomind.agents.agent4_memory import MemoryAgent
from echomind.db.redis_state import RedisState
from echomind.schemas.enums import MasteryStatus
from echomind.schemas.models import (
    ChildProfile,
    ConceptQueue,
    ParentUpdate,
    TeacherSummary,
)


class GraphAction(str, Enum):
    INITIAL_SEQUENCE = "initial_sequence"
    RE_SEQUENCE = "re_sequence"
    END_SESSION = "end_session"


class GraphState(TypedDict):
    session_id: str
    child_id: Optional[str]
    action: GraphAction
    concept_queue: Optional[ConceptQueue]
    teacher_summary: Optional[TeacherSummary]
    parent_update: Optional[ParentUpdate]
    error: Optional[str]


def _router(state: GraphState) -> str:
    if state["action"] == GraphAction.END_SESSION:
        return "memory_processing"
    return "curriculum_sequencing"


def _make_curriculum_node(llm_router: Any, redis: Any, db_session_factory: Any):
    from echomind.db.base import ChildProfileModel

    async def curriculum_sequencing_node(state: GraphState) -> dict:
        session_id = state["session_id"]
        child_id = state.get("child_id")
        action = state["action"]
        redis_state = RedisState(redis)
        agent = CurriculumAgent(redis_state, llm_router)

        if action == GraphAction.INITIAL_SEQUENCE:
            db = db_session_factory()
            try:
                model = (
                    db.query(ChildProfileModel)
                    .filter(ChildProfileModel.child_id == child_id)
                    .first()
                )
                if model is not None:
                    cm = {}
                    for k, v in (model.concept_mastery or {}).items():
                        if isinstance(v, MasteryStatus):
                            cm[k] = v
                        elif isinstance(v, str):
                            cm[k] = MasteryStatus(v)
                        else:
                            cm[k] = MasteryStatus.not_started
                    profile = ChildProfile(
                        child_id=model.child_id,
                        modality_weights=dict(model.modality_weights or {}),
                        concept_mastery=cm,
                        avg_session_depth_s=model.avg_session_depth_s or 0.0,
                        time_of_day_pattern=dict(model.time_of_day_pattern or {}),
                        updated_at=model.updated_at or datetime.now(timezone.utc),
                        total_xp=getattr(model, "total_xp", 0) or 0,
                        streak_days=getattr(model, "streak_days", 0) or 0,
                        last_session_date=getattr(model, "last_session_date", None),
                    )
                else:
                    profile = ChildProfile(
                        child_id=child_id,
                        updated_at=datetime.now(timezone.utc),
                    )
            finally:
                db.close()

            queue = await agent.start_session(session_id, profile)
            return {"concept_queue": queue}

        if action == GraphAction.RE_SEQUENCE:
            queue = await agent.check_and_advance(session_id)
            return {"concept_queue": queue}

        return {"error": f"Unknown action for curriculum: {action}"}

    return curriculum_sequencing_node


def _make_memory_node(llm_router: Any, redis: Any, db_session_factory: Any):
    async def memory_processing_node(state: GraphState) -> dict:
        session_id = state["session_id"]
        child_id = state.get("child_id")
        db = db_session_factory()
        try:
            redis_state = RedisState(redis)
            agent = MemoryAgent(redis_state, db, llm_router)
            result = await agent.process_session(session_id, child_id)
            return {
                "teacher_summary": result["teacher_summary"],
                "parent_update": result["parent_update"],
            }
        finally:
            db.close()

    return memory_processing_node


def build_graph(llm_router: Any, redis: Any, db_session_factory: Any):
    graph = StateGraph(GraphState)

    graph.add_node(
        "curriculum_sequencing",
        _make_curriculum_node(llm_router, redis, db_session_factory),
    )
    graph.add_node(
        "memory_processing",
        _make_memory_node(llm_router, redis, db_session_factory),
    )

    graph.add_conditional_edges(
        START,
        _router,
        {
            "curriculum_sequencing": "curriculum_sequencing",
            "memory_processing": "memory_processing",
        },
    )

    graph.add_edge("curriculum_sequencing", END)
    graph.add_edge("memory_processing", END)

    return graph.compile(checkpointer=MemorySaver())
