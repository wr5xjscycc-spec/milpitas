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
    lightning = "lightning"
    double_tap = "double_tap"
    hat_trick = "hat_trick"
    zen = "zen"
    night_owl = "night_owl"
    early_bird = "early_bird"
    explorer_star = "explorer_star"
    bounce_back = "bounce_back"
    zone_ace = "zone_ace"
    cursor_explorer = "cursor_explorer"
    hot_streak_zone = "hot_streak_zone"


class PowerUpType(str, Enum):
    double_stars = "double_stars"
    shield = "shield"
    star_magnet = "star_magnet"
    rainbow_burst = "rainbow_burst"
    time_warp = "time_warp"


class PowerUp(BaseModel):
    power_up_type: PowerUpType
    granted_at: datetime
    expires_at: datetime
    used: bool = False


class LevelUpEvent(BaseModel):
    child_id: str
    old_level: int
    new_level: int
    new_level_name: str
    ts: datetime


class StreakMilestone(BaseModel):
    child_id: str
    streak_type: str
    count: int
    ts: datetime


class ComboEvent(BaseModel):
    session_id: str
    child_id: str
    stars: list[StarType]
    total_value: int
    multiplier: float
    final_value: int
    ts: datetime


LEVEL_NAMES: dict[int, str] = {
    0: "Seedling",
    1: "Sprout",
    2: "Blossom",
    3: "Star Chaser",
    4: "Moon Dancer",
    5: "Sun Keeper",
    6: "Sky Rider",
    7: "Cloud Jumper",
    8: "Rainbow Maker",
    9: "Dream Weaver",
    10: "EchoMind Champion",
}


class RewardEvent(BaseModel):
    session_id: str
    child_id: str
    reward_type: StarType
    value: int
    ts: datetime
    message: str = ""


class GameState(BaseModel):
    child_id: str
    total_stars: int
    session_stars: int
    focus_streak: int
    correct_streak: int
    level: int
    badges: list[str]
    multiplier: float
    level_name: str = ""


class BadgeDefinition(BaseModel):
    slug: str
    name: str
    description: str
    threshold: int
