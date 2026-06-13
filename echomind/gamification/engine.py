from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from echomind.gamification.messages import get_reward_message
from echomind.schemas.enums import GradeOutcome
from echomind.schemas.gamification import (
    LEVEL_NAMES,
    ComboEvent,
    GameState,
    PowerUp,
    PowerUpType,
    RewardEvent,
    StarType,
)
from echomind.schemas.models import EngagementSample, GradeResult, ScreenSample


def xp_level_name(total_xp: int) -> str:
    if total_xp < 50:
        return "Seedling"
    if total_xp < 150:
        return "Explorer"
    if total_xp < 350:
        return "Thinker"
    if total_xp < 700:
        return "Scholar"
    if total_xp < 1200:
        return "Champion"
    return "Genius"


def xp_to_next_level(total_xp: int) -> int:
    thresholds = [50, 150, 350, 700, 1200]
    for threshold in thresholds:
        if total_xp < threshold:
            return threshold - total_xp
    return 0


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
                    message=get_reward_message(StarType.focus),
                )
                events.append(event)
                await self._publish_reward(session_id, event)
                await self._add_session_stars(session_id, child_id, 10)
                focus_streak = 0

                consecutive_fw = await self.redis.incr(
                    f"game:{session_id}:consecutive_focus_windows"
                )
                zen_emitted = await self.redis.get(
                    f"game:{session_id}:zen_emitted"
                )
                if consecutive_fw >= 10 and not zen_emitted:
                    await self.redis.set(f"game:{session_id}:zen_emitted", "1")
                    zen_event = RewardEvent(
                        session_id=session_id,
                        child_id=child_id,
                        reward_type=StarType.zen,
                        value=30,
                        ts=now,
                        message=get_reward_message(StarType.zen),
                    )
                    events.append(zen_event)
                    await self._publish_reward(session_id, zen_event)
                    await self._add_session_stars(session_id, child_id, 30)
                    await self._grant_powerup(
                        session_id, child_id, PowerUpType.time_warp, 60
                    )

                if multiplier >= 3.0:
                    double_granted = await self.redis.get(
                        f"game:{session_id}:double_stars_granted"
                    )
                    if not double_granted:
                        await self.redis.set(
                            f"game:{session_id}:double_stars_granted", "1"
                        )
                        await self._grant_powerup(
                            session_id, child_id, PowerUpType.double_stars, 60
                        )

                if multiplier >= 2.0:
                    magnet_granted = await self.redis.get(
                        f"game:{session_id}:star_magnet_granted"
                    )
                    if not magnet_granted:
                        await self.redis.set(
                            f"game:{session_id}:star_magnet_granted", "1"
                        )
                        await self._grant_powerup(
                            session_id, child_id, PowerUpType.star_magnet, 120
                        )

                await self._check_badges(child_id, session_id=session_id)
        elif sample.score < 0.35:
            focus_streak = 0
            await self.redis.set(f"game:{session_id}:focus_windows", 0)
            await self.redis.set(f"game:{session_id}:multiplier", "1.0")
            await self.redis.set(f"game:{session_id}:consecutive_focus_windows", 0)
            await self.redis.delete(f"game:{session_id}:zen_emitted")

        await self.redis.set(f"game:{session_id}:focus_streak", focus_streak)
        return events

    async def on_screen_sample(
        self,
        session_id: str,
        child_id: str,
        sample: ScreenSample,
    ) -> list[RewardEvent]:
        now = datetime.now(timezone.utc)
        events: list[RewardEvent] = []

        if (
            sample.zone_accuracy == 1.0
            and sample.zones_visited == 1
            and 0 < sample.click_latency_ms < 5000
        ):
            event = RewardEvent(
                session_id=session_id,
                child_id=child_id,
                reward_type=StarType.zone_ace,
                value=20,
                ts=now,
                message=get_reward_message(StarType.zone_ace),
            )
            events.append(event)
            await self._publish_reward(session_id, event)
            await self._add_session_stars(session_id, child_id, event.value)

        if sample.zones_visited >= 4:
            event = RewardEvent(
                session_id=session_id,
                child_id=child_id,
                reward_type=StarType.cursor_explorer,
                value=15,
                ts=now,
                message=get_reward_message(StarType.cursor_explorer),
            )
            events.append(event)
            await self._publish_reward(session_id, event)
            await self._add_session_stars(session_id, child_id, event.value)

        streak_key = f"game:{session_id}:zone_ace_streak"
        if sample.zone_accuracy == 1.0 and sample.zones_visited == 1:
            streak = int(await self.redis.incr(streak_key))
            if streak >= 3:
                event = RewardEvent(
                    session_id=session_id,
                    child_id=child_id,
                    reward_type=StarType.hot_streak_zone,
                    value=25,
                    ts=now,
                    message=get_reward_message(StarType.hot_streak_zone),
                )
                events.append(event)
                await self._publish_reward(session_id, event)
                await self._add_session_stars(session_id, child_id, event.value)
                await self.redis.set(streak_key, 0)
        else:
            await self.redis.set(streak_key, 0)

        if events:
            await self._check_badges(child_id, session_id=session_id)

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
                    message=get_reward_message(StarType.speed),
                )
                events.append(event)
                await self._publish_reward(session_id, event)
                await self._add_session_stars(session_id, child_id, 15)

            if grade.latency_ms is not None and grade.latency_ms < 3000:
                event = RewardEvent(
                    session_id=session_id,
                    child_id=child_id,
                    reward_type=StarType.lightning,
                    value=20,
                    ts=now,
                    message=get_reward_message(StarType.lightning),
                )
                events.append(event)
                await self._publish_reward(session_id, event)
                await self._add_session_stars(session_id, child_id, 20)

            ts_now = now.timestamp()
            await self.redis.lpush(
                f"game:{session_id}:correct_timestamps", ts_now
            )
            await self.redis.ltrim(
                f"game:{session_id}:correct_timestamps", 0, 2
            )

            timestamps_raw = await self.redis.lrange(
                f"game:{session_id}:correct_timestamps", 0, -1
            )
            timestamps = [float(t) for t in timestamps_raw]

            if len(timestamps) >= 2:
                if timestamps[0] - timestamps[1] <= 60.0:
                    dt_event = RewardEvent(
                        session_id=session_id,
                        child_id=child_id,
                        reward_type=StarType.double_tap,
                        value=25,
                        ts=now,
                        message=get_reward_message(StarType.double_tap),
                    )
                    events.append(dt_event)
                    await self._publish_reward(session_id, dt_event)
                    await self._add_session_stars(session_id, child_id, 25)

            if len(timestamps) >= 3:
                if timestamps[0] - timestamps[2] <= 90.0:
                    ht_event = RewardEvent(
                        session_id=session_id,
                        child_id=child_id,
                        reward_type=StarType.hat_trick,
                        value=50,
                        ts=now,
                        message=get_reward_message(StarType.hat_trick),
                    )
                    events.append(ht_event)
                    await self._publish_reward(session_id, ht_event)
                    await self._add_session_stars(session_id, child_id, 50)
                    await self._grant_powerup(
                        session_id, child_id, PowerUpType.shield, 60
                    )

            if grade.t.hour >= 19:
                no_event = RewardEvent(
                    session_id=session_id,
                    child_id=child_id,
                    reward_type=StarType.night_owl,
                    value=15,
                    ts=now,
                    message=get_reward_message(StarType.night_owl),
                )
                events.append(no_event)
                await self._publish_reward(session_id, no_event)
                await self._add_session_stars(session_id, child_id, 15)

            if grade.t.hour < 9:
                eb_event = RewardEvent(
                    session_id=session_id,
                    child_id=child_id,
                    reward_type=StarType.early_bird,
                    value=15,
                    ts=now,
                    message=get_reward_message(StarType.early_bird),
                )
                events.append(eb_event)
                await self._publish_reward(session_id, eb_event)
                await self._add_session_stars(session_id, child_id, 15)

            concept_domain = await self._get_concept_domain(grade.concept_id)
            if concept_domain is not None:
                recent_domains_raw = await self.redis.lrange(
                    f"game:{session_id}:recent_domains", 0, -1
                )
                recent_domains = [
                    d.decode() if isinstance(d, bytes) else d
                    for d in recent_domains_raw
                ]
                if len(recent_domains) >= 3 and concept_domain not in recent_domains:
                    ex_event = RewardEvent(
                        session_id=session_id,
                        child_id=child_id,
                        reward_type=StarType.explorer_star,
                        value=35,
                        ts=now,
                        message=get_reward_message(StarType.explorer_star),
                    )
                    events.append(ex_event)
                    await self._publish_reward(session_id, ex_event)
                    await self._add_session_stars(session_id, child_id, 35)

                await self.redis.lpush(
                    f"game:{session_id}:recent_domains", concept_domain
                )
                await self.redis.ltrim(
                    f"game:{session_id}:recent_domains", 0, 2
                )

            last_shift_raw = await self.redis.get(
                f"game:{session_id}:last_modality_shift_ts"
            )
            if last_shift_raw is not None:
                last_shift = float(last_shift_raw)
                if ts_now - last_shift <= 30.0:
                    bb_event = RewardEvent(
                        session_id=session_id,
                        child_id=child_id,
                        reward_type=StarType.bounce_back,
                        value=30,
                        ts=now,
                        message=get_reward_message(StarType.bounce_back),
                    )
                    events.append(bb_event)
                    await self._publish_reward(session_id, bb_event)
                    await self._add_session_stars(session_id, child_id, 30)

            if correct_streak >= 5:
                value = 20 * correct_streak
                event = RewardEvent(
                    session_id=session_id,
                    child_id=child_id,
                    reward_type=StarType.streak,
                    value=value,
                    ts=now,
                    message=get_reward_message(StarType.streak),
                )
                events.append(event)
                await self._publish_reward(session_id, event)
                await self._add_session_stars(session_id, child_id, value)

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
                    message=get_reward_message(StarType.comeback),
                )
                events.append(event)
                await self._publish_reward(session_id, event)
                await self._add_session_stars(session_id, child_id, 30)
        else:
            correct_streak = 0
            await self.redis.delete(f"game:{session_id}:correct_timestamps")

        await self.redis.set(f"game:{session_id}:correct_streak", correct_streak)

        if concept_depth >= 2:
            await self.redis.incr(f"game:{child_id}:brave_count")
            event = RewardEvent(
                session_id=session_id,
                child_id=child_id,
                reward_type=StarType.brave,
                value=25,
                ts=now,
                message=get_reward_message(StarType.brave),
            )
            events.append(event)
            await self._publish_reward(session_id, event)
            await self._add_session_stars(session_id, child_id, 25)

        await self.redis.hset(
            f"game:{session_id}:concept_outcomes",
            grade.concept_id,
            grade.outcome.value,
        )

        star_events = [e for e in events if e.reward_type != StarType.focus]
        if len(star_events) >= 2:
            total_value = sum(e.value for e in star_events)
            multiplier = float(
                await self.redis.get(f"game:{session_id}:multiplier") or 1.0
            )
            combo = ComboEvent(
                session_id=session_id,
                child_id=child_id,
                stars=[e.reward_type for e in star_events],
                total_value=total_value,
                multiplier=multiplier,
                final_value=int(total_value * multiplier),
                ts=now,
            )
            await self._publish_combo(session_id, combo)

        await self._check_badges(child_id, session_id=session_id)
        return events

    async def on_modality_shift(self, session_id: str) -> None:
        now = datetime.now(timezone.utc)
        await self.redis.set(
            f"game:{session_id}:last_modality_shift_ts", str(now.timestamp())
        )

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
            level_name=LEVEL_NAMES.get(level, ""),
        )

    async def flush_session(self, session_id: str, child_id: str) -> None:
        keys = [
            f"game:{session_id}:focus_streak",
            f"game:{session_id}:correct_streak",
            f"game:{session_id}:session_stars",
            f"game:{session_id}:multiplier",
            f"game:{session_id}:focus_windows",
            f"game:{session_id}:concept_outcomes",
            f"game:{session_id}:correct_timestamps",
            f"game:{session_id}:consecutive_focus_windows",
            f"game:{session_id}:last_modality_shift_ts",
            f"game:{session_id}:powerups",
            f"game:{session_id}:recent_domains",
        ]
        for key in keys:
            await self.redis.delete(key)

        await self._check_badges(child_id)

    async def _publish_reward(self, session_id: str, event: RewardEvent) -> None:
        payload = event.model_dump_json()
        await self.redis.rpush(f"game:{session_id}:rewards", payload)
        await self.redis.publish(f"game:{session_id}:rewards", payload)

    async def _publish_combo(self, session_id: str, combo: ComboEvent) -> None:
        payload = combo.model_dump_json()
        await self.redis.publish(f"game:{session_id}:combos", payload)

    async def _add_session_stars(
        self, session_id: str, child_id: str, value: int
    ) -> None:
        await self.redis.incrby(f"game:{session_id}:session_stars", value)
        await self.redis.incrby(f"game:{child_id}:total_stars", value)

    async def _get_last_concept_outcome(
        self, session_id: str, concept_id: str
    ) -> GradeOutcome | None:
        raw = await self.redis.hget(f"game:{session_id}:concept_outcomes", concept_id)
        if raw is None:
            return None
        outcome_str = raw.decode() if isinstance(raw, bytes) else raw
        return GradeOutcome(outcome_str)

    async def _check_badges(
        self, child_id: str, session_id: str | None = None
    ) -> None:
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

        badges_before = len(existing)
        for slug, condition in checks:
            if condition and slug not in existing:
                await self.redis.sadd(f"game:{child_id}:badges", slug)
                existing.add(slug)

        badges_after = len(existing)
        if badges_before // 5 != badges_after // 5 and session_id is not None:
            sid = session_id
            await self._grant_powerup(
                sid, child_id, PowerUpType.rainbow_burst, 300
            )

    async def _get_concept_domain(self, concept_id: str) -> str | None:
        raw = await self.redis.hget("concept:domains", concept_id)
        if raw is None:
            return None
        return raw.decode() if isinstance(raw, bytes) else raw

    async def track_concept_domain(
        self, concept_id: str, domain: str
    ) -> None:
        await self.redis.hset("concept:domains", concept_id, domain)

    async def _grant_powerup(
        self,
        session_id: str,
        child_id: str,
        power_up_type: PowerUpType,
        duration_s: int,
    ) -> PowerUp:
        now = datetime.now(timezone.utc)
        powerup = PowerUp(
            power_up_type=power_up_type,
            granted_at=now,
            expires_at=now + timedelta(seconds=duration_s),
            used=False,
        )
        payload = powerup.model_dump_json()
        await self.redis.rpush(f"game:{session_id}:powerups", payload)
        await self.redis.incr(f"game:{child_id}:total_powerups")
        return powerup

    async def get_active_powerups(self, session_id: str) -> list[PowerUp]:
        raw = await self.redis.lrange(f"game:{session_id}:powerups", 0, -1)
        now = datetime.now(timezone.utc)
        result: list[PowerUp] = []
        for item in raw:
            pu = PowerUp.model_validate_json(item)
            if not pu.used and pu.expires_at > now:
                result.append(pu)
        return result

    async def activate_powerup(
        self, session_id: str, power_up_type: PowerUpType
    ) -> PowerUp | None:
        raw = await self.redis.lrange(f"game:{session_id}:powerups", 0, -1)
        now = datetime.now(timezone.utc)
        powerups = [PowerUp.model_validate_json(item) for item in raw]
        for i, pu in enumerate(powerups):
            if (
                pu.power_up_type == power_up_type
                and not pu.used
                and pu.expires_at > now
            ):
                powerups[i].used = True
                await self.redis.lset(
                    f"game:{session_id}:powerups",
                    i,
                    powerups[i].model_dump_json(),
                )
                return powerups[i]
        return None

    async def get_level_info(
        self, child_id: str
    ) -> dict[str, object]:
        total_stars = int(await self.redis.get(f"game:{child_id}:total_stars") or 0)
        level = min(total_stars // 100, 10)
        stars_to_next = ((level + 1) * 100) - total_stars
        return {
            "level": level,
            "level_name": LEVEL_NAMES.get(level, ""),
            "total_stars": total_stars,
            "stars_to_next_level": stars_to_next,
        }
