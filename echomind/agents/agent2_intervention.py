from __future__ import annotations

from datetime import datetime

from echomind.db.redis_state import RedisState
from echomind.llm import LLMRouter, LLMTask
from echomind.schemas.enums import InterventionTrigger, ModalityChannel
from echomind.schemas.models import EngagementSample, InterventionRecord, ModalityShift

DEBOUNCE_THRESHOLD = 0.35
HARD_FLOOR_THRESHOLD = 0.15
DEBOUNCE_DURATION_S = 6.0
HARD_FLOOR_DURATION_S = 2.0
COOLDOWN_S = 45.0
RECOVERY_WINDOW_S = 30.0
MIN_RECOVERY_HOLD_S = 10.0

_CHANNEL_ORDER: list[ModalityChannel] = [
    ModalityChannel.novelty_drop,
    ModalityChannel.rhythm_led,
    ModalityChannel.character_led,
    ModalityChannel.color_flood,
    ModalityChannel.quiet_reset,
]


class InterventionAgent:
    def __init__(
        self,
        redis_state: RedisState,
        llm_router: LLMRouter | None = None,
    ):
        self.redis = redis_state
        self.llm = llm_router

        self._history: list[EngagementSample] = []
        self._last_intervention_t: datetime | None = None
        self._failed_channels: set[ModalityChannel] = set()
        self._pending_recovery: InterventionRecord | None = None

    @property
    def failed_channels(self) -> set[ModalityChannel]:
        return self._failed_channels

    async def evaluate(self, sample: EngagementSample) -> ModalityShift | None:
        self._history.append(sample)
        now = sample.t
        score = sample.score

        if self._pending_recovery is not None:
            self._track_recovery(sample)

        if self._last_intervention_t is not None:
            cooldown_elapsed = (now - self._last_intervention_t).total_seconds()
            if cooldown_elapsed < COOLDOWN_S:
                return None

        trigger = self._detect_trigger(now, score)
        if trigger is None:
            return None

        channel = await self._select_channel(sample.session_id, trigger)
        intensity = 0.5 if trigger == InterventionTrigger.debounce else 0.8

        shift = ModalityShift(
            session_id=sample.session_id,
            t=now,
            channel=channel,
            intensity=intensity,
            reason=(
                f"{trigger.value}: engagement {score:.3f}, channel {channel.value}"
            ),
            triggered_by=trigger,
        )

        record = InterventionRecord(
            session_id=sample.session_id,
            t=now,
            channel=channel,
            intensity=intensity,
            triggered_by=trigger,
            engagement_before=score,
        )

        await self.redis.publish_modality_shift(sample.session_id, shift)
        await self.redis.push_intervention(sample.session_id, record)

        self._last_intervention_t = now
        self._pending_recovery = record

        return shift

    def _detect_trigger(
        self, now: datetime, score: float
    ) -> InterventionTrigger | None:
        if not self._history:
            return None

        if score < HARD_FLOOR_THRESHOLD:
            recent = [
                s
                for s in self._history
                if (now - s.t).total_seconds() <= HARD_FLOOR_DURATION_S
            ]
            if len(recent) >= 1 and all(s.score < HARD_FLOOR_THRESHOLD for s in recent):
                return InterventionTrigger.hard_floor

        # Debounce: consecutive low samples at end of history
        streak_start = len(self._history) - 1
        while (
            streak_start >= 0 and self._history[streak_start].score < DEBOUNCE_THRESHOLD
        ):
            streak_start -= 1
        streak_start += 1

        if streak_start < len(self._history):
            streak_first = self._history[streak_start]
            duration = (now - streak_first.t).total_seconds()
            if duration > DEBOUNCE_DURATION_S:
                return InterventionTrigger.debounce

        return None

    async def _select_channel(
        self, session_id: str, trigger: InterventionTrigger
    ) -> ModalityChannel:
        available = [ch for ch in _CHANNEL_ORDER if ch not in self._failed_channels]
        if not available:
            return ModalityChannel.quiet_reset

        if len(available) == 1:
            return available[0]

        if self.llm is not None:
            return await self._llm_select_channel(session_id, available, trigger)

        return available[0]

    async def _llm_select_channel(
        self,
        session_id: str,
        available: list[ModalityChannel],
        trigger: InterventionTrigger,
    ) -> ModalityChannel:
        channels_str = ", ".join(c.value for c in available)
        messages: list[dict[str, str]] = [
            {
                "role": "system",
                "content": (
                    "You are an intervention selection engine. "
                    "Select the best modality channel to re-engage a child "
                    "who has become disengaged."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Session {session_id}. Trigger: {trigger.value}. "
                    f"Available channels: {channels_str}. "
                    "Select the best channel."
                ),
            },
        ]
        response = self.llm.complete(
            task=LLMTask.INTERVENTION_DISAMBIGUATION,
            messages=messages,
        )
        text = response.text.lower()
        for ch in available:
            if ch.value in text:
                return ch
        return available[0]

    def _track_recovery(self, sample: EngagementSample) -> None:
        if self._pending_recovery is None:
            return
        record = self._pending_recovery
        elapsed = (sample.t - record.t).total_seconds()

        if elapsed > RECOVERY_WINDOW_S:
            if record.recovered is not True:
                record.recovered = False
                record.recovery_time_s = RECOVERY_WINDOW_S
                self._failed_channels.add(record.channel)
            self._pending_recovery = None
            return

        if record.recovered is not None:
            return

        if sample.score >= sample.baseline:
            record.recovered = True
            record.recovery_time_s = elapsed
        elif elapsed >= RECOVERY_WINDOW_S:
            record.recovered = False
            record.recovery_time_s = RECOVERY_WINDOW_S
            self._failed_channels.add(record.channel)
            self._pending_recovery = None
