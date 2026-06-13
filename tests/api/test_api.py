from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session, sessionmaker

from echomind.api.app import (
    app,
    get_db,
    get_redis,
    get_runtime,
)
from echomind.db.base import (
    Base,
    ChildProfileModel,
    ParentUpdateModel,
    TeacherSummaryModel,
)
from echomind.schemas.enums import InterventionTrigger, ModalityChannel
from echomind.schemas.models import (
    EngagementSample,
    GradeResult,
    ParentUpdate,
    SignalFrame,
    TeacherSummary,
)


@compiles(JSONB, "sqlite")
def _compile_jsonb_sqlite(element, compiler, **kw):
    return "JSON"


T0 = datetime(2026, 6, 13, 12, 0, 0, tzinfo=timezone.utc)


class StubSessionRuntime:
    async def start_session(self, child_id: str) -> str:
        return "test-session-001"

    async def ingest_signal(
        self, session_id: str, frame: SignalFrame
    ) -> EngagementSample | None:
        return EngagementSample(
            session_id=session_id,
            t=frame.t,
            score=0.75,
            baseline=0.5,
            vocal_energy=frame.vocal_energy_rms,
        )

    async def submit_grade(self, session_id: str, grade: GradeResult) -> None:
        return None

    async def end_session(self, session_id: str) -> tuple[TeacherSummary, ParentUpdate]:
        ts = TeacherSummary(
            session_id=session_id,
            child_id="test-child",
            text="Teacher summary text",
            elof_mappings=[],
            generated_at=T0,
        )
        pu = ParentUpdate(
            session_id=session_id,
            child_id="test-child",
            text="Parent update text",
            generated_at=T0,
        )
        return ts, pu


@pytest.fixture
def stub_runtime() -> StubSessionRuntime:
    return StubSessionRuntime()


@pytest.fixture
def override_runtime(stub_runtime: StubSessionRuntime) -> Any:
    app.dependency_overrides[get_runtime] = lambda: stub_runtime
    yield
    app.dependency_overrides.pop(get_runtime, None)


@pytest.fixture
def test_db_session() -> Any:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )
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
def override_db(test_db_session: Session) -> Any:
    app.dependency_overrides[get_db] = lambda: test_db_session
    yield
    app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def shared_fake_redis():
    from fakeredis.aioredis import FakeRedis

    return FakeRedis()


@pytest.fixture
def override_redis(shared_fake_redis) -> Any:
    app.dependency_overrides[get_redis] = lambda: shared_fake_redis
    yield
    app.dependency_overrides.pop(get_redis, None)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


class TestHealth:
    def test_health(self, client: TestClient) -> None:
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}


class TestCreateSession:
    def test_creates_session(self, client: TestClient, override_runtime: Any) -> None:
        resp = client.post("/sessions", json={"child_id": "child-123"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["session_id"] == "test-session-001"

    def test_missing_child_id(self, client: TestClient, override_runtime: Any) -> None:
        resp = client.post("/sessions", json={})
        assert resp.status_code == 422


class TestSignalsWebSocket:
    def test_signal_ingestion(self, client: TestClient, override_runtime: Any) -> None:
        with client.websocket_connect("/sessions/test-sid/signals") as ws:
            frame = {
                "session_id": "test-sid",
                "t": "2026-06-13T12:00:00Z",
                "vocal_energy_rms": 0.42,
                "vad_speech_prob": 0.85,
                "touch_events": [],
                "prompt_shown_at": None,
                "first_interaction_at": None,
            }
            ws.send_json(frame)
            sample = ws.receive_json()
            assert sample["session_id"] == "test-sid"
            assert sample["score"] == 0.75
            assert abs(sample["vocal_energy"] - 0.42) < 1e-6


class TestSubmitGrade:
    def test_submits_grade(self, client: TestClient, override_runtime: Any) -> None:
        resp = client.post(
            "/sessions/test-sid/grade",
            json={
                "session_id": "test-sid",
                "t": "2026-06-13T12:00:00Z",
                "concept_id": "counting_1_5",
                "item_id": "item-001",
                "outcome": "correct",
                "latency_ms": 1200,
            },
        )
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}

    def test_session_id_mismatch(
        self, client: TestClient, override_runtime: Any
    ) -> None:
        resp = client.post(
            "/sessions/test-sid/grade",
            json={
                "session_id": "other-sid",
                "t": "2026-06-13T12:00:00Z",
                "concept_id": "counting_1_5",
                "item_id": "item-001",
                "outcome": "correct",
            },
        )
        assert resp.status_code == 400


class TestEndSession:
    def test_ends_session(self, client: TestClient, override_runtime: Any) -> None:
        resp = client.post("/sessions/test-sid/end")
        assert resp.status_code == 200
        data = resp.json()
        assert data["teacher"]["text"] == "Teacher summary text"
        assert data["parent"]["text"] == "Parent update text"
        assert data["teacher"]["session_id"] == "test-sid"
        assert data["parent"]["session_id"] == "test-sid"


class TestGetSummary:
    def test_returns_summaries(
        self, client: TestClient, override_db: Any, test_db_session: Session
    ) -> None:
        test_db_session.add(
            TeacherSummaryModel(
                session_id="sess-1",
                child_id="child-1",
                text="Teacher report",
                elof_mappings=[],
                generated_at=T0,
            )
        )
        test_db_session.add(
            ParentUpdateModel(
                session_id="sess-1",
                child_id="child-1",
                text="Parent report",
                generated_at=T0,
            )
        )
        test_db_session.commit()

        resp = client.get("/sessions/sess-1/summary")
        assert resp.status_code == 200
        data = resp.json()
        assert data["session_id"] == "sess-1"
        assert data["child_id"] == "child-1"
        assert data["teacher_summary"]["text"] == "Teacher report"
        assert data["parent_update"]["text"] == "Parent report"

    def test_no_summaries(self, client: TestClient, override_db: Any) -> None:
        resp = client.get("/sessions/nonexistent/summary")
        assert resp.status_code == 200
        data = resp.json()
        assert data["teacher_summary"] is None
        assert data["parent_update"] is None
        assert data["child_id"] is None


class TestGetProfile:
    def test_returns_profile(
        self, client: TestClient, override_db: Any, test_db_session: Session
    ) -> None:
        test_db_session.add(
            ChildProfileModel(
                child_id="child-1",
                modality_weights={},
                concept_mastery={},
                avg_session_depth_s=300.0,
                time_of_day_pattern={},
                updated_at=T0,
                total_xp=350,
                streak_days=2,
                last_session_date="2026-06-13",
            )
        )
        test_db_session.commit()

        resp = client.get("/children/child-1/profile")
        assert resp.status_code == 200
        data = resp.json()
        assert data["child_id"] == "child-1"
        assert data["avg_session_depth_s"] == 300.0
        assert data["total_xp"] == 350
        assert data["streak_days"] == 2
        assert data["last_session_date"] == "2026-06-13"

    def test_not_found(self, client: TestClient, override_db: Any) -> None:
        resp = client.get("/children/nonexistent/profile")
        assert resp.status_code == 404


@pytest.mark.integration
class TestModalityWebSocket:
    def test_modality_push(self, client: TestClient) -> None:
        with client.websocket_connect("/sessions/test-sid/modality") as ws:
            from fakeredis.aioredis import FakeRedis

            from echomind.db.redis_state import RedisState
            from echomind.schemas.models import ModalityShift

            fake = FakeRedis()
            rstate = RedisState(fake)

            import asyncio

            asyncio.run(
                rstate.publish_modality_shift(
                    "test-sid",
                    ModalityShift(
                        session_id="test-sid",
                        t=T0,
                        channel=ModalityChannel.rhythm_led,
                        intensity=0.7,
                        reason="engagement drop",
                        triggered_by=InterventionTrigger.debounce,
                    ),
                )
            )
            received = ws.receive_json()
            assert received["session_id"] == "test-sid"
            assert received["channel"] == "rhythm_led"


class TestScreenLatest:
    def test_screen_latest_returns_404_when_no_data(self, client):
        resp = client.get("/sessions/no-such-session/screen/latest")
        assert resp.status_code == 404

    def test_clips_upload_saves_file(self, tmp_path, monkeypatch, client):
        import io

        monkeypatch.setattr("echomind.api.app.CLIPS_DIR", str(tmp_path))
        resp = client.post(
            "/sessions/test-sid/clips",
            files={"clip": ("test.webm", io.BytesIO(b"fake-video-data"), "video/webm")},
            data={"trigger": "combo", "t": "2026-06-13T12:00:00Z"},
            headers={"X-API-Key": ""},
        )
        assert resp.status_code == 200
        assert "path" in resp.json()
