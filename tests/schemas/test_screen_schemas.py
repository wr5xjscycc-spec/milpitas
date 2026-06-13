def test_screen_frame_imports():
    from echomind.schemas.models import (
        ScreenEventType,
        ScreenFrame,
        ScreenSample,
        ZoneType,
    )
    assert ZoneType.answer_zone == "answer_zone"
    assert ScreenEventType.click == "click"


def test_screen_frame_validates():
    from datetime import datetime, timezone
    from echomind.schemas.models import ScreenEventType, ScreenFrame, ZoneType
    f = ScreenFrame(
        session_id="s1",
        t=datetime.now(timezone.utc),
        zone=ZoneType.answer_zone,
        event_type=ScreenEventType.click,
        x_pct=0.5,
        y_pct=0.3,
        is_correct_zone=True,
    )
    assert f.dwell_ms == 0


def test_screen_sample_validates():
    from datetime import datetime, timezone
    from echomind.schemas.models import ScreenSample, ZoneType
    s = ScreenSample(
        session_id="s1",
        t=datetime.now(timezone.utc),
        zone_accuracy=0.8,
        miss_rate=0.2,
        cursor_entropy=0.4,
        dominant_zone=ZoneType.answer_zone,
        zones_visited=3,
        click_latency_ms=1200,
    )
    assert s.zone_accuracy == 0.8
