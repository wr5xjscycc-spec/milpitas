from datetime import datetime
from enum import Enum

from pydantic import BaseModel

from echomind.schemas.enums import (
    Domain,
    GradeOutcome,
    InterventionTrigger,
    MasteryStatus,
    ModalityChannel,
)


class ZoneType(str, Enum):
    answer_zone = "answer_zone"
    distractor = "distractor"
    character = "character"
    navigation = "navigation"
    reward = "reward"
    idle = "idle"


class ScreenEventType(str, Enum):
    click = "click"
    dwell = "dwell"
    move = "move"


class TouchEvent(BaseModel):
    ts: datetime
    x: float | None = None
    y: float | None = None


class SignalFrame(BaseModel):
    session_id: str
    t: datetime
    vocal_energy_rms: float
    vad_speech_prob: float
    touch_events: list[TouchEvent] = []
    prompt_shown_at: datetime | None = None
    first_interaction_at: datetime | None = None


class ScreenFrame(BaseModel):
    session_id: str
    t: datetime
    zone: ZoneType
    event_type: ScreenEventType
    x_pct: float
    y_pct: float
    dwell_ms: int = 0
    is_correct_zone: bool


class ScreenSample(BaseModel):
    session_id: str
    t: datetime
    zone_accuracy: float
    miss_rate: float
    cursor_entropy: float
    dominant_zone: ZoneType
    zones_visited: int
    click_latency_ms: int


class EngagementSample(BaseModel):
    session_id: str
    t: datetime
    score: float
    baseline: float
    vocal_energy: float
    response_latency_ms: float | None = None
    tap_tempo_variance: float | None = None
    is_baseline_phase: bool = False


class ModalityShift(BaseModel):
    session_id: str
    t: datetime
    channel: ModalityChannel
    intensity: float
    reason: str
    triggered_by: InterventionTrigger


class InterventionRecord(BaseModel):
    session_id: str
    t: datetime
    channel: ModalityChannel
    intensity: float
    triggered_by: InterventionTrigger
    engagement_before: float
    recovered: bool | None = None
    recovery_time_s: float | None = None
    recovery_held_s: float | None = None


class ConceptNode(BaseModel):
    id: str
    domain: Domain
    subdomain: str
    label: str
    prerequisites: list[str] = []
    indicators: list[str] = []
    perseus_item_ids: list[str] = []


class GradeResult(BaseModel):
    session_id: str
    t: datetime
    concept_id: str
    item_id: str
    outcome: GradeOutcome
    latency_ms: int | None = None


class ConceptQueue(BaseModel):
    session_id: str
    queue: list[str] = []
    current: str | None = None
    deferred: list[str] = []


class ConceptLogEntry(BaseModel):
    session_id: str
    t: datetime
    concept_id: str
    item_id: str | None = None
    outcome: GradeOutcome | None = None
    disengagement_flagged: bool = False


class ChildProfile(BaseModel):
    child_id: str
    modality_weights: dict[str, float] = {}
    concept_mastery: dict[str, MasteryStatus] = {}
    avg_session_depth_s: float = 0.0
    time_of_day_pattern: dict[str, float] = {}
    updated_at: datetime
    total_xp: int = 0
    streak_days: int = 0
    last_session_date: str | None = None


class SessionRecord(BaseModel):
    session_id: str
    child_id: str
    started_at: datetime
    ended_at: datetime
    baseline: float = 0.0
    engagement_timeseries: list[EngagementSample] = []
    intervention_log: list[InterventionRecord] = []
    concept_log: list[ConceptLogEntry] = []
    grade_results: list[GradeResult] = []


class ElofMapping(BaseModel):
    domain: Domain
    subdomain: str
    status: MasteryStatus


class TeacherSummary(BaseModel):
    session_id: str
    child_id: str
    text: str
    elof_mappings: list[ElofMapping] = []
    generated_at: datetime


class ParentUpdate(BaseModel):
    session_id: str
    child_id: str
    text: str
    generated_at: datetime


class GeneratedQuestion(BaseModel):
    type: str
    prompt: str
    options: list[str]
    correct_index: int | None = None
    correct_order: list[int] | None = None
    explanation: str


class QuestionBatch(BaseModel):
    concept_id: str
    questions: list[GeneratedQuestion]

