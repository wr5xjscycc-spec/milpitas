from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from echomind.schemas.enums import GradeOutcome
from echomind.schemas.gamification import GameState, RewardEvent, StarType
from echomind.schemas.models import EngagementSample, GradeResult


class GamificationEngine:
    def __init__(self, redis: Any) -> None:
        self.redis = redis

    async def on_engagement_sample(
        self,
        session_id: str,
        child_id: str,
        sample: EngagementSample,
    ) -> list[RewardEvent]:
        events: list[RewardEvent] = []
        now = datetime.now(timezone.utc)

        focus_streak = int(await self.redis.get(f"game:{session_id}:focus_streak") or 0)

        if sample.score >= 0.6:
            focus_streak += 1
            if focus_streak >= 10:
                focus_windows = int(
                    await self.redis.get(f"game:{session_id}:focus_windows") or 0
                )
                focus_windows += 1
                multiplier = min(1.0 + focus_windows * 0.25, 3.0)
                await self.redis.set(f"game:{session_id}:focus_windows", focus_windows)
                await self.redis.set(f"game:{session_id}:multiplier", str(multiplier))

                event = RewardEvent(
                    session_id=session_id,
                    child_id=child_id,
                    reward_type=StarType.focus,
                    value=10,
                    ts=now,
                )
                events.append(event)
                await self._publish_reward(session_id, event)
                await self._add_session_stars(session_id, 10)
                focus_streak = 0
                await self._check_badges(child_id, session_id=session_id)
        elif sample.score < 0.35:
            focus_streak = 0
            await self.redis.set(f"game:{session_id}:focus_windows", 0)
            await self.redis.set(f"game:{session_id}:multiplier", "1.0")

        await self.redis.set(f"game:{session_id}:focus_streak", focus_streak)
        return events

    async def on_grade(
        self,
        session_id: str,
        child_id: str,
        grade: GradeResult,
        concept_depth: int,
    ) -> list[RewardEvent]:
        events: list[RewardEvent] = []
        now = datetime.now(timezone.utc)

        correct_streak = int(
            await self.redis.get(f"game:{session_id}:correct_streak") or 0
        )

        if grade.outcome == GradeOutcome.correct:
            correct_streak += 1

            if grade.latency_ms is not None and grade.latency_ms <= 10000:
                event = RewardEvent(
                    session_id=session_id,
                    child_id=child_id,
                    reward_type=StarType.speed,
                    value=15,
                    ts=now,
                )
                events.append(event)
                await self._publish_reward(session_id, event)
                await self._add_session_stars(session_id, 15)

            if correct_streak >= 5:
                value = 20 * correct_streak
                event = RewardEvent(
                    session_id=session_id,
                    child_id=child_id,
                    reward_type=StarType.streak,
                    value=value,
                    ts=now,
                )
                events.append(event)
                await self._publish_reward(session_id, event)
                await self._add_session_stars(session_id, value)

            last_outcome = await self._get_last_concept_outcome(
                session_id, grade.concept_id
            )
            if last_outcome == GradeOutcome.incorrect:
                await self.redis.incr(f"game:{child_id}:comeback_count:{session_id}")
                event = RewardEvent(
                    session_id=session_id,
                    child_id=child_id,
                    reward_type=StarType.comeback,
                    value=30,
                    ts=now,
                )
                events.append(event)
                await self._publish_reward(session_id, event)
                await self._add_session_stars(session_id, 30)
        else:
            correct_streak = 0

        await self.redis.set(f"game:{session_id}:correct_streak", correct_streak)

        if concept_depth >= 2:
            await self.redis.incr(f"game:{child_id}:brave_count")
            event = RewardEvent(
                session_id=session_id,
                child_id=child_id,
                reward_type=StarType.brave,
                value=25,
                ts=now,
            )
            events.append(event)
            await self._publish_reward(session_id, event)
            await self._add_session_stars(session_id, 25)

        await self.redis.hset(
            f"game:{session_id}:concept_outcomes",
            grade.concept_id,
            grade.outcome.value,
        )

        await self._check_badges(child_id, session_id=session_id)
        return events

    async def get_game_state(
        self,
        child_id: str,
        session_id: str | None = None,
    ) -> GameState:
        total_stars = int(await self.redis.get(f"game:{child_id}:total_stars") or 0)
        session_stars = 0
        focus_streak = 0
        correct_streak = 0
        multiplier = 1.0

        if session_id is not None:
            session_stars = int(
                await self.redis.get(f"game:{session_id}:session_stars") or 0
            )
            focus_streak = int(
                await self.redis.get(f"game:{session_id}:focus_streak") or 0
            )
            correct_streak = int(
                await self.redis.get(f"game:{session_id}:correct_streak") or 0
            )
            multiplier = float(
                await self.redis.get(f"game:{session_id}:multiplier") or 1.0
            )

        level = min(total_stars // 100, 10)
        raw_badges = await self.redis.smembers(f"game:{child_id}:badges")
        badges = [b.decode() if isinstance(b, bytes) else b for b in raw_badges]

        return GameState(
            child_id=child_id,
            total_stars=total_stars,
            session_stars=session_stars,
            focus_streak=focus_streak,
            correct_streak=correct_streak,
            level=level,
            badges=badges,
            multiplier=multiplier,
        )

    async def flush_session(self, session_id: str, child_id: str) -> None:
        session_stars = int(
            await self.redis.get(f"game:{session_id}:session_stars") or 0
        )
        if session_stars > 0:
            await self.redis.incrby(f"game:{child_id}:total_stars", session_stars)

        keys = [
            f"game:{session_id}:focus_streak",
            f"game:{session_id}:correct_streak",
            f"game:{session_id}:session_stars",
            f"game:{session_id}:multiplier",
            f"game:{session_id}:focus_windows",
            f"game:{session_id}:concept_outcomes",
        ]
        for key in keys:
            await self.redis.delete(key)

        await self._check_badges(child_id)

    async def _publish_reward(self, session_id: str, event: RewardEvent) -> None:
        payload = event.model_dump_json()
        await self.redis.rpush(f"game:{session_id}:rewards", payload)
        await self.redis.publish(f"game:{session_id}:rewards", payload)

    async def _add_session_stars(self, session_id: str, value: int) -> None:
        await self.redis.incrby(f"game:{session_id}:session_stars", value)

    async def _get_last_concept_outcome(
        self, session_id: str, concept_id: str
    ) -> GradeOutcome | None:
        raw = await self.redis.hget(f"game:{session_id}:concept_outcomes", concept_id)
        if raw is None:
            return None
        outcome_str = raw.decode() if isinstance(raw, bytes) else raw
        return GradeOutcome(outcome_str)

    async def _check_badges(self, child_id: str, session_id: str | None = None) -> None:
        total_stars = int(await self.redis.get(f"game:{child_id}:total_stars") or 0)

        existing_raw = await self.redis.smembers(f"game:{child_id}:badges")
        existing = {b.decode() if isinstance(b, bytes) else b for b in existing_raw}

        checks: list[tuple[str, bool]] = [
            ("seedling", total_stars >= 10),
            ("sprout", total_stars >= 50),
            ("explorer", total_stars >= 100),
        ]

        if total_stars >= 500:
            checks.append(("champion", True))

        if session_id is not None:
            fw = int(await self.redis.get(f"game:{session_id}:focus_windows") or 0)
            checks.append(("focus-ninja", fw >= 5))

            cs = int(await self.redis.get(f"game:{session_id}:correct_streak") or 0)
            checks.append(("streak-master", cs >= 5))

            bc = int(await self.redis.get(f"game:{child_id}:brave_count") or 0)
            checks.append(("brave-heart", bc >= 3))

            cc = int(
                await self.redis.get(f"game:{child_id}:comeback_count:{session_id}")
                or 0
            )
            checks.append(("comeback-kid", cc >= 3))

        for slug, condition in checks:
            if condition and slug not in existing:
                await self.redis.sadd(f"game:{child_id}:badges", slug)
