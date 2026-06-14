from __future__ import annotations

import json
import os
import re
import time
from collections.abc import AsyncIterator, Generator
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from echomind.agents.agent6_question_generator import QuestionGeneratorAgent
from echomind.api.auth import verify_api_key
from echomind.config import Settings
from echomind.db.base import ChildProfileModel, ParentUpdateModel, TeacherSummaryModel
from echomind.db.session import get_session as _get_db_session
from echomind.gamification.engine import xp_level_name, xp_to_next_level
from echomind.schemas.gamification import ComboEvent, PowerUpType, RewardEvent
from echomind.schemas.models import (
    ChildProfile,
    GradeResult,
    ModalityShift,
    ParentUpdate,
    QuestionBatch,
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


class GenerateQuestionsRequest(BaseModel):
    concept_id: str
    mastery_level: str = "not_started"
    prior_wrong_answers: list[str] = []
    child_age: int = 5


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


@app.post("/sessions/{sid}/questions", response_model=QuestionBatch, dependencies=[Depends(verify_api_key)])
async def generate_questions(
    sid: str,
    body: GenerateQuestionsRequest,
    runtime: Any = Depends(get_runtime),
    redis: Any = Depends(get_redis),
) -> QuestionBatch:
    agent = QuestionGeneratorAgent(runtime._llm_router, redis)
    return await agent.generate(
        concept_id=body.concept_id,
        mastery_level=body.mastery_level,
        prior_wrong_answers=body.prior_wrong_answers,
        child_age=body.child_age,
    )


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
        total_xp=getattr(row, "total_xp", 0) or 0,
        streak_days=getattr(row, "streak_days", 0) or 0,
        last_session_date=getattr(row, "last_session_date", None),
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


PERSEUS_DIR = Path(__file__).resolve().parent.parent / "data" / "perseus_items"


def _parse_perseus_item(item_id: str, concept_id: str, raw: dict) -> dict | None:
    """Extract question text + choices from Perseus JSON."""
    question_block = raw.get("question", {})
    content = question_block.get("content", "")
    widgets = question_block.get("widgets", {})

    question_text = re.sub(r"\[\[☃[^\]]+\]\]", "", content).strip()

    radio_widget = next(
        (w for w in widgets.values() if w.get("type") in ("image-radio", "radio")),
        None,
    )
    if not radio_widget:
        return None

    choices_raw = radio_widget.get("options", {}).get("choices", [])
    choices = []
    for choice in choices_raw:
        choice_content = choice.get("content", "")
        ref_match = re.search(r"\[\[☃\s+(\S+)\s+\d+\]\]", choice_content)
        if ref_match:
            ref_id = ref_match.group(1)
            ref_widget = widgets.get(ref_id, {})
            label = ref_widget.get("options", {}).get("alt", choice_content)
        else:
            label = (
                re.sub(r"\[\[☃[^\]]+\]\]", "", choice_content).strip()
                or choice_content
            )
        choices.append({"label": label, "correct": bool(choice.get("correct", False))})

    if not choices:
        return None

    return {
        "item_id": item_id,
        "concept_id": concept_id,
        "question": question_text or f"Question from {concept_id}",
        "choices": choices,
    }


@app.get("/concepts/{concept_id}/items", dependencies=[Depends(verify_api_key)])
async def get_concept_items(concept_id: str):
    files = sorted(PERSEUS_DIR.glob(f"{concept_id}_item_*.json"))
    if not files:
        raise HTTPException(404, f"No items found for concept '{concept_id}'")

    items = []
    for f in files:
        raw = json.loads(f.read_text())
        parsed = _parse_perseus_item(f.stem, concept_id, raw)
        if parsed:
            items.append(parsed)

    return {"concept_id": concept_id, "items": items}


@app.get("/children/{child_id}/mastery", dependencies=[Depends(verify_api_key)])
async def get_child_mastery(child_id: str, db: Session = Depends(get_db)):
    row = db.execute(
        select(ChildProfileModel).where(ChildProfileModel.child_id == child_id)
    ).scalar_one_or_none()
    if not row:
        return {"child_id": child_id, "mastery": {}}
    STATUS_MAP = {"progressing": "learning", "needs_revisit": "review"}
    mapped = {k: STATUS_MAP.get(v, v) for k, v in dict(row.concept_mastery).items()}
    return {"child_id": child_id, "mastery": mapped}


@app.get("/children/{child_id}/stats", dependencies=[Depends(verify_api_key)])
async def get_child_stats(child_id: str, db: Session = Depends(get_db)):
    row = db.execute(
        select(ChildProfileModel).where(ChildProfileModel.child_id == child_id)
    ).scalar_one_or_none()

    if not row:
        return {
            "child_id": child_id,
            "streak_days": 0,
            "total_xp": 0,
            "level_name": xp_level_name(0),
            "xp_to_next": xp_to_next_level(0),
        }

    total_xp = getattr(row, "total_xp", 0) or 0
    streak_days = getattr(row, "streak_days", 0) or 0
    level_name = xp_level_name(total_xp)
    xp_to_next = xp_to_next_level(total_xp)

    return {
        "child_id": child_id,
        "streak_days": streak_days,
        "total_xp": total_xp,
        "level_name": level_name,
        "xp_to_next": xp_to_next,
    }
