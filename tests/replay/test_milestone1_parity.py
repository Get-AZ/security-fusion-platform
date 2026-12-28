# tests/replay/test_milestone1_parity.py
from datetime import datetime, timedelta, timezone

from contracts.fusion_event_v1 import EventKind, FusionEventV1
from fusion_engine.rules.v1_badge_motion import BadgeMotionRuleV1, detect_stale_feeds


def test_replay_with_duplicates_and_late_arrival_is_deterministic() -> None:
    """Replaying the same batch with duplicates and out-of-order arrivals yields one alert."""
    base_ts = datetime(2026, 12, 26, 18, 0, 0, tzinfo=timezone.utc)
    badge = FusionEventV1(
        site_id="site-a",
        area_id="door-north-01",
        source_id="pacs-a1",
        kind=EventKind.ACCESS_CONTROL,
        source_seq=101,
        event_ts=base_ts,
        payload={"badge_status": "granted"},
    )
    late_motion = FusionEventV1(
        site_id="site-a",
        area_id="door-north-01",
        source_id="vms-a1",
        kind=EventKind.VIDEO_DETECTION,
        source_seq=502,
        event_ts=base_ts + timedelta(seconds=12),
        payload={"label": "person", "confidence": 0.94},
    )

    rule = BadgeMotionRuleV1(window_seconds=30)

    # First pass: normal order.
    alerts_run_1 = rule.evaluate([badge, late_motion], stale_sources=set())
    # Second pass: duplicate badge + out-of-order replay.
    alerts_run_2 = rule.evaluate([late_motion, badge, badge], stale_sources=set())

    assert len(alerts_run_1) == 1
    assert len(alerts_run_2) == 1
    assert alerts_run_1[0].alert_id == alerts_run_2[0].alert_id
    assert alerts_run_1[0].correlation_key == alerts_run_2[0].correlation_key
    assert alerts_run_1[0].incomplete_evidence is False


def test_silent_heartbeat_emits_separate_feed_stale_alert() -> None:
    """Stopping a source heartbeat emits a FEED_STALE alert separate from fusion alerts."""
    stale = detect_stale_feeds({"site-b:vms-b1": 125.0, "site-a:pacs-a1": 5.0}, threshold_seconds=60.0)

    assert len(stale) == 1
    assert stale[0].alert_type == "FEED_STALE"
    assert stale[0].incomplete_evidence is True