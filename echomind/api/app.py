from __future__ import annotations

import os
from collections.abc import AsyncIterator, Generator
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from echomind.api.auth import verify_api_key
from echomind.config import Settings
from echomind.db.base import ChildProfileModel, ParentUpdateModel, TeacherSummaryModel
from echomind.db.session import get_session as _get_db_session
from echomind.schemas.gamification import ComboEvent, PowerUpType, RewardEvent
from echomind.schemas.models import (
    ChildProfile,
    GradeResult,
    ModalityShift,
    ParentUpdate,
    SignalFrame,
    TeacherSummary,
)

CLIPS_DIR = str(Path(__file__).parent.parent.parent / "data" / "clips")

app = FastAPI(title="EchoMind")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class CreateSessionRequest(BaseModel):
    child_id: str


class CreateSessionResponse(BaseModel):
    session_id: str


async def get_runtime() -> Any:
    cached = getattr(get_runtime, "_cached", None)
    if cached is not None:
        return cached

    from redis.asyncio import Redis as AsyncRedis

    from echomind.db.session import SessionLocal
    from echomind.graph.runtime import SessionRuntime
    from echomind.llm.router import LLMRouter

    settings = Settings()
    redis = AsyncRedis.from_url(settings.redis_url)
    llm_router = LLMRouter(settings)
    rt = SessionRuntime(
        redis=redis,
        db_session_factory=SessionLocal,
        llm_router=llm_router,
    )
    get_runtime._cached = rt
    return rt


def get_db() -> Generator[Session, None, None]:
    yield from _get_db_session()


async def get_redis() -> AsyncIterator[Any]:
    from redis.asyncio import Redis as AsyncRedis

    settings = Settings()
    redis = AsyncRedis.from_url(settings.redis_url)
    try:
        yield redis
    finally:
        await redis.close()


async def get_gamification_engine(
    redis: Any = Depends(get_redis),
) -> Any:
    from echomind.gamification.engine import GamificationEngine

    return GamificationEngine(redis)


async def subscribe_modality(
    session_id: str, redis: Any
) -> AsyncIterator[ModalityShift]:
    pubsub = redis.pubsub()
    channel = f"session:{session_id}:modality"
    await pubsub.subscribe(channel)

    try:
        async for msg in pubsub.listen():
            if msg["type"] == "message":
                data = msg["data"]
                if isinstance(data, bytes):
                    data = data.decode()
                yield ModalityShift.model_validate_json(data)
    finally:
        await pubsub.unsubscribe()
        await pubsub.close()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/sessions", response_model=CreateSessionResponse, dependencies=[Depends(verify_api_key)])
async def create_session(
    body: CreateSessionRequest,
    runtime: Any = Depends(get_runtime),
):
    session_id = await runtime.start_session(body.child_id)
    return CreateSessionResponse(session_id=session_id)


@app.websocket("/sessions/{sid}/signals")
async def signals_ws(
    websocket: WebSocket,
    sid: str,
    runtime: Any = Depends(get_runtime),
):
    await websocket.accept()
    try:
        while True:
            raw = await websocket.receive_json()
            frame = SignalFrame(**raw)
            sample = await runtime.ingest_signal(sid, frame)
            if sample is not None:
                await websocket.send_json(sample.model_dump(mode="json"))
    except WebSocketDisconnect:
        pass


@app.websocket("/sessions/{sid}/modality")
async def modality_ws(websocket: WebSocket, sid: str, redis: Any = Depends(get_redis)):
    await websocket.accept()
    try:
        async for shift in subscribe_modality(sid, redis):
            await websocket.send_json(shift.model_dump(mode="json"))
    except WebSocketDisconnect:
        pass


@app.post("/sessions/{sid}/grade", dependencies=[Depends(verify_api_key)])
async def submit_grade(
    sid: str,
    grade: GradeResult,
    runtime: Any = Depends(get_runtime),
):
    if grade.session_id != sid:
        raise HTTPException(400, "session_id mismatch")
    await runtime.submit_grade(sid, grade)
    return {"status": "ok"}


@app.post("/sessions/{sid}/end", dependencies=[Depends(verify_api_key)])
async def end_session(
    sid: str,
    runtime: Any = Depends(get_runtime),
):
    teacher, parent = await runtime.end_session(sid)
    return {"teacher": teacher, "parent": parent}


@app.get("/sessions/{sid}/summary", dependencies=[Depends(verify_api_key)])
async def get_session_summary(
    sid: str,
    db: Session = Depends(get_db),
):
    teacher_row = db.execute(
        select(TeacherSummaryModel).where(TeacherSummaryModel.session_id == sid)
    ).scalar_one_or_none()
    parent_row = db.execute(
        select(ParentUpdateModel).where(ParentUpdateModel.session_id == sid)
    ).scalar_one_or_none()

    child_id = None
    if teacher_row:
        child_id = teacher_row.child_id
    elif parent_row:
        child_id = parent_row.child_id

    return {
        "session_id": sid,
        "child_id": child_id,
        "teacher_summary": TeacherSummary(
            session_id=teacher_row.session_id,
            child_id=teacher_row.child_id,
            text=teacher_row.text,
            elof_mappings=teacher_row.elof_mappings,
            generated_at=teacher_row.generated_at,
        ).model_dump(mode="json")
        if teacher_row
        else None,
        "parent_update": ParentUpdate(
            session_id=parent_row.session_id,
            child_id=parent_row.child_id,
            text=parent_row.text,
            generated_at=parent_row.generated_at,
        ).model_dump(mode="json")
        if parent_row
        else None,
    }


@app.get("/children/{child_id}/profile", dependencies=[Depends(verify_api_key)])
async def get_child_profile(
    child_id: str,
    db: Session = Depends(get_db),
):
    row = db.execute(
        select(ChildProfileModel).where(ChildProfileModel.child_id == child_id)
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(404, "child not found")

    return ChildProfile(
        child_id=row.child_id,
        modality_weights=row.modality_weights,
        concept_mastery=row.concept_mastery,
        avg_session_depth_s=row.avg_session_depth_s,
        time_of_day_pattern=row.time_of_day_pattern,
        updated_at=row.updated_at,
    )


@app.get("/children/{child_id}/game-state", dependencies=[Depends(verify_api_key)])
async def get_game_state(
    child_id: str,
    runtime: Any = Depends(get_runtime),
):
    state = await runtime._gamification.get_game_state(child_id)
    return state.model_dump(mode="json")


@app.get("/sessions/{sid}/rewards", dependencies=[Depends(verify_api_key)])
async def get_session_rewards(
    sid: str,
    redis: Any = Depends(get_redis),
):
    raw = await redis.lrange(f"game:{sid}:rewards", 0, -1)
    events = [RewardEvent.model_validate_json(r) for r in raw]
    return [e.model_dump(mode="json") for e in events]


@app.websocket("/sessions/{sid}/game/rewards")
async def rewards_ws(websocket: WebSocket, sid: str, redis: Any = Depends(get_redis)):
    await websocket.accept()
    pubsub = redis.pubsub()
    channel = f"game:{sid}:rewards"
    await pubsub.subscribe(channel)

    try:
        async for msg in pubsub.listen():
            if msg["type"] == "message":
                data = msg["data"]
                if isinstance(data, bytes):
                    data = data.decode()
                await websocket.send_json(
                    RewardEvent.model_validate_json(data).model_dump(mode="json")
                )
    except WebSocketDisconnect:
        pass
    finally:
        await pubsub.unsubscribe()
        await pubsub.close()


@app.websocket("/sessions/{sid}/screen")
async def screen_ws(
    sid: str,
    websocket: WebSocket,
    runtime: Any = Depends(get_runtime),
):
    await websocket.accept()
    try:
        while True:
            raw = await websocket.receive_json()
            from echomind.schemas.models import ScreenFrame

            frame_data = dict(raw)
            frame_data["session_id"] = sid
            frame = ScreenFrame.model_validate(frame_data)
            sample = await runtime.process_screen_frame(sid, frame)
            await websocket.send_json(sample.model_dump(mode="json"))
    except WebSocketDisconnect:
        pass


@app.get("/sessions/{sid}/screen/latest", dependencies=[Depends(verify_api_key)])
async def get_screen_latest(sid: str, redis: Any = Depends(get_redis)):
    from echomind.schemas.models import ScreenSample

    raw = await redis.get(f"session:{sid}:screen_latest")
    if raw is None:
        raise HTTPException(status_code=404, detail="No screen data for session")
    return ScreenSample.model_validate_json(raw)


@app.post("/sessions/{sid}/clips", dependencies=[Depends(verify_api_key)])
async def upload_clip(
    sid: str,
    clip: UploadFile,
    trigger: str = Form("session_end"),
    t: str = Form(""),
):
    safe_ts = (t or str(int(time.time()))).replace(":", "-")
    safe_trigger = trigger.replace("/", "_").replace(" ", "-") or "clip"
    safe_filename = Path(clip.filename or "clip.webm").name
    filename = f"{safe_ts}-{safe_trigger}-{safe_filename}"
    session_dir = Path(CLIPS_DIR) / sid
    session_dir.mkdir(parents=True, exist_ok=True)
    path = session_dir / filename
    contents = await clip.read()
    path.write_bytes(contents)
    return {"path": str(path), "size": len(contents)}


@app.get("/sessions/{sid}/powerups", dependencies=[Depends(verify_api_key)])
async def get_session_powerups(
    sid: str,
    engine: Any = Depends(get_gamification_engine),
):
    powerups = await engine.get_active_powerups(sid)
    return [p.model_dump(mode="json") for p in powerups]


@app.get("/children/{child_id}/level", dependencies=[Depends(verify_api_key)])
async def get_child_level(
    child_id: str,
    engine: Any = Depends(get_gamification_engine),
):
    return await engine.get_level_info(child_id)


@app.websocket("/sessions/{sid}/game/combos")
async def combos_ws(
    websocket: WebSocket,
    sid: str,
    redis: Any = Depends(get_redis),
):
    await websocket.accept()
    pubsub = redis.pubsub()
    channel = f"game:{sid}:combos"
    await pubsub.subscribe(channel)

    try:
        async for msg in pubsub.listen():
            if msg["type"] == "message":
                data = msg["data"]
                if isinstance(data, bytes):
                    data = data.decode()
                await websocket.send_json(
                    ComboEvent.model_validate_json(data).model_dump(mode="json")
                )
    except WebSocketDisconnect:
        pass
    finally:
        await pubsub.unsubscribe()
        await pubsub.close()


class ActivatePowerUpRequest(BaseModel):
    power_up_type: PowerUpType


@app.post("/sessions/{sid}/powerup/activate", dependencies=[Depends(verify_api_key)])
async def activate_powerup(
    sid: str,
    body: ActivatePowerUpRequest,
    engine: Any = Depends(get_gamification_engine),
):
    powerup = await engine.activate_powerup(sid, body.power_up_type)
    if powerup is None:
        raise HTTPException(404, "no unused power-up found")
    return powerup.model_dump(mode="json")
