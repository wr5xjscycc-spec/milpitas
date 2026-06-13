from __future__ import annotations

from datetime import datetime, timezone
from statistics import mean, stdev

from echomind.db.redis_state import RedisState
from echomind.schemas.models import EngagementSample, SignalFrame


class SensorAgent:
    def __init__(self, redis_state: RedisState, *, baseline_duration_s: float = 90.0):
        self.redis = redis_state
        self.baseline_duration_s = baseline_duration_s

        self._frames: list[SignalFrame] = []
        self._baseline_rms: list[float] = []
        self._baseline_vad: list[float] = []
        self._baseline_value: float = 0.5
        self._baseline_start: datetime | None = None
        self._baseline_complete: bool = False
        self._last_tick: datetime | None = None

    @property
    def is_baseline_phase(self) -> bool:
        return not self._baseline_complete

    def ingest(self, frame: SignalFrame) -> None:
        self._frames.append(frame)

    async def tick(self, now: datetime | None = None) -> EngagementSample | None:
        if now is None:
            now = datetime.now(timezone.utc)

        if not self._frames:
            return None

        if self._baseline_start is None:
            earliest = min(f.t for f in self._frames)
            self._baseline_start = earliest

        tick_frames = self._consume_tick_frames(now)
        if not tick_frames:
            return None

        mean_rms = mean(f.vocal_energy_rms for f in tick_frames)
        mean_vad = mean(f.vad_speech_prob for f in tick_frames)
        session_id = tick_frames[-1].session_id

        if not self._baseline_complete:
            elapsed = (now - self._baseline_start).total_seconds()
            self._baseline_rms.append(mean_rms)
            self._baseline_vad.append(mean_vad)
            if elapsed >= self.baseline_duration_s:
                self._finalize_baseline()
            else:
                sample = self._build_sample(
                    session_id=session_id,
                    t=now,
                    score=0.5,
                    vocal_energy=mean_rms,
                    baseline=self._baseline_value,
                    is_baseline=True,
                )
                await self._persist(sample)
                return sample

        latency = self._compute_latency(tick_frames)
        tap_var = self._compute_tap_variance(tick_frames)

        zone_accuracy: float | None = None
        raw_screen = await self.redis._redis.get(f"session:{session_id}:screen_latest")
        if raw_screen:
            from echomind.schemas.models import ScreenSample
            screen = ScreenSample.model_validate_json(raw_screen)
            zone_accuracy = screen.zone_accuracy

        score = self._compute_score(mean_rms, mean_vad, latency, tap_var, zone_accuracy=zone_accuracy)

        sample = self._build_sample(
            session_id=session_id,
            t=now,
            score=score,
            vocal_energy=mean_rms,
            baseline=self._baseline_value,
            latency=latency,
            tap_var=tap_var,
            is_baseline=False,
        )
        await self._persist(sample)
        return sample

    def _consume_tick_frames(self, now: datetime) -> list[SignalFrame]:
        if self._last_tick is None:
            result = [f for f in self._frames if f.t <= now]
        else:
            result = [f for f in self._frames if self._last_tick < f.t <= now]
        self._last_tick = now
        return result

    def _finalize_baseline(self) -> None:
        if self._baseline_rms:
            baseline_rms = mean(self._baseline_rms)
        else:
            baseline_rms = 0.1
        if self._baseline_vad:
            baseline_vad = mean(self._baseline_vad)
        else:
            baseline_vad = 0.1
        self._baseline_value = baseline_rms * 0.5 + baseline_vad * 0.5
        self._baseline_complete = True

    def _compute_score(
        self,
        mean_rms: float,
        mean_vad: float,
        latency: tuple[float | None, float | None] | None = None,
        tap_var: tuple[float | None, float | None] | None = None,
        zone_accuracy: float | None = None,
    ) -> float:
        bl_rms = mean(self._baseline_rms) if self._baseline_rms else 0.1
        bl_vad = mean(self._baseline_vad) if self._baseline_vad else 0.1

        rms_ratio = min(mean_rms / max(bl_rms, 0.001), 1.0)
        vad_ratio = min(mean_vad / max(bl_vad, 0.001), 1.0)
        vocal_component = rms_ratio * 0.5 + vad_ratio * 0.5

        latency_component = 0.5
        if latency is not None and latency[0] is not None:
            latency_component = max(0.0, 1.0 - latency[0] / 10000.0)

        tap_component = 0.5
        if tap_var is not None and tap_var[0] is not None:
            tap_component = max(0.0, 1.0 - min(tap_var[0], 5.0) / 5.0)

        if zone_accuracy is not None:
            score = (
                0.35 * vocal_component
                + 0.25 * latency_component
                + 0.25 * tap_component
                + 0.15 * zone_accuracy
            )
        else:
            score = 0.4 * vocal_component + 0.3 * latency_component + 0.3 * tap_component

        return max(0.0, min(1.0, score))

    def _compute_latency(
        self, frames: list[SignalFrame]
    ) -> tuple[float | None, float | None]:
        prompt_times = [
            f.prompt_shown_at for f in frames if f.prompt_shown_at is not None
        ]
        interaction_times = [
            f.first_interaction_at for f in frames if f.first_interaction_at is not None
        ]
        if not prompt_times or not interaction_times:
            return None, None

        latencies_ms: list[float] = []
        for pt in prompt_times:
            later = [it for it in interaction_times if it >= pt]
            if later:
                latencies_ms.append((min(later) - pt).total_seconds() * 1000.0)

        if not latencies_ms:
            return None, None

        avg = mean(latencies_ms)
        return avg, avg

    def _compute_tap_variance(
        self, frames: list[SignalFrame]
    ) -> tuple[float | None, float | None]:
        all_touches = []
        for f in frames:
            all_touches.extend(f.touch_events)
        if len(all_touches) < 3:
            return None, None

        all_touches.sort(key=lambda t: t.ts)
        intervals = []
        for i in range(1, len(all_touches)):
            delta = (all_touches[i].ts - all_touches[i - 1].ts).total_seconds()
            intervals.append(delta)

        if len(intervals) < 2:
            return None, None

        var = stdev(intervals) ** 2
        return var, var

    def _build_sample(
        self,
        session_id: str,
        t: datetime,
        score: float,
        vocal_energy: float,
        baseline: float,
        is_baseline: bool,
        latency: tuple[float | None, float | None] | None = None,
        tap_var: tuple[float | None, float | None] | None = None,
    ) -> EngagementSample:
        latency_ms = latency[0] if latency else None
        tap_var_val = tap_var[0] if tap_var else None
        return EngagementSample(
            session_id=session_id,
            t=t,
            score=round(score, 4),
            baseline=round(baseline, 4),
            vocal_energy=vocal_energy,
            response_latency_ms=latency_ms,
            tap_tempo_variance=tap_var_val,
            is_baseline_phase=is_baseline,
        )

    async def _persist(self, sample: EngagementSample) -> None:
        await self.redis.push_engagement(sample.session_id, sample)
        phase_str = "baseline" if sample.is_baseline_phase else "active"
        await self.redis.set_session_state(
            session_id=sample.session_id,
            score=str(round(sample.score, 4)),
            baseline=str(round(sample.baseline, 4)),
            phase=phase_str,
        )
