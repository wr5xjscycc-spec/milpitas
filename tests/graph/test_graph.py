from __future__ import annotations

from datetime import datetime, timezone

import pytest
from fakeredis.aioredis import FakeRedis
from langgraph.graph.state import CompiledStateGraph
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker

from echomind.config import Settings
from echomind.db.base import Base
from echomind.graph.graph import GraphAction, build_graph
from echomind.llm import LLMRouter


@compiles(JSONB, "sqlite")
def _compile_jsonb_sqlite(type_, compiler, **kw):
    return "JSON"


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
def db_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    testing_session = sessionmaker(bind=engine)
    session = testing_session()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def db_factory(db_session):
    def factory():
        return db_session.__class__(bind=db_session.get_bind())

    return factory


@pytest.fixture
def graph(redis, llm_router, db_factory):
    return build_graph(llm_router, redis, db_factory)


class TestBuildGraph:
    async def test_compiles(self, graph: CompiledStateGraph):
        assert graph is not None
        assert isinstance(graph, CompiledStateGraph)

    async def test_routes_to_curriculum(self, graph: CompiledStateGraph):
        result = await graph.ainvoke(
            {
                "session_id": "test-session",
                "child_id": "child-1",
                "action": GraphAction.INITIAL_SEQUENCE,
                "concept_queue": None,
                "teacher_summary": None,
                "parent_update": None,
                "error": None,
            },
            {"configurable": {"thread_id": "test-thread-1"}},
        )
        assert result["concept_queue"] is not None
        assert result["concept_queue"].session_id == "test-session"
        assert result["teacher_summary"] is None
        assert result["parent_update"] is None
        assert result["error"] is None

    async def test_routes_to_memory(self, graph: CompiledStateGraph, redis):
        from echomind.db.redis_state import RedisState

        rs = RedisState(redis)
        await rs.push_engagement(
            "end-session",
            _make_sample("end-session", t=datetime.now(timezone.utc)),
        )

        result = await graph.ainvoke(
            {
                "session_id": "end-session",
                "child_id": "child-1",
                "action": GraphAction.END_SESSION,
                "concept_queue": None,
                "teacher_summary": None,
                "parent_update": None,
                "error": None,
            },
            {"configurable": {"thread_id": "test-thread-2"}},
        )
        assert result["teacher_summary"] is not None
        assert result["parent_update"] is not None
        assert result["teacher_summary"].child_id == "mock-child"
        assert result["parent_update"].child_id == "mock-child"

    async def test_re_sequence_no_grade_noop(self, graph: CompiledStateGraph):
        result = await graph.ainvoke(
            {
                "session_id": "re-seq",
                "child_id": "child-1",
                "action": GraphAction.RE_SEQUENCE,
                "concept_queue": None,
                "teacher_summary": None,
                "parent_update": None,
                "error": None,
            },
            {"configurable": {"thread_id": "test-thread-3"}},
        )
        assert result["error"] is None


def _make_sample(session_id: str, t: datetime | None = None):
    from echomind.schemas.models import EngagementSample

    return EngagementSample(
        session_id=session_id,
        t=t or datetime.now(timezone.utc),
        score=0.8,
        baseline=0.5,
        vocal_energy=0.6,
        response_latency_ms=100.0,
        tap_tempo_variance=0.1,
        is_baseline_phase=False,
    )
