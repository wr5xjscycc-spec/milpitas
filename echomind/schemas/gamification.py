from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel


class StarType(str, Enum):
    focus = "focus"
    speed = "speed"
    streak = "streak"
    brave = "brave"
    comeback = "comeback"


class RewardEvent(BaseModel):
    session_id: str
    child_id: str
    reward_type: StarType
    value: int
    ts: datetime


class GameState(BaseModel):
    child_id: str
    total_stars: int
    session_stars: int
    focus_streak: int
    correct_streak: int
    level: int
    badges: list[str]
    multiplier: float


class BadgeDefinition(BaseModel):
    slug: str
    name: str
    description: str
    threshold: int
