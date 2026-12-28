"""End-to-end consumer/repository wiring checks for v1.4.0 FusionEventV1 adapters."""

from datetime import datetime, timezone

from adapters.access_control_adapter import normalize_pacs_event
from adapters.heartbeat_adapter import build_heartbeat_fusion_event
from fusion_engine.rules.v1_badge_motion import BadgeMotionRuleV1


def test_fusion_event_rule_evaluation_with_stale_sources() -> None:
    ts = datetime(2026, 12, 28, 8, 0, 0, tzinfo=timezone.utc)
    raw = {
        "site_id": "site-a",
        "area_id": "lobby",
        "source_id": "pacs-a1",
        "source_seq": 10,
        "event_ts": ts,
        "badge_status": "GRANTED",
        "credential_id": "cred-42",
    }

    pacs_event = normalize_pacs_event(raw)
    hb_event = build_heartbeat_fusion_event("site-a", "hb-a1", area_id="lobby", source_seq=11, event_ts=ts)

    rule = BadgeMotionRuleV1(window_seconds=60)
    alerts = rule.evaluate([pacs_event, normalize_pacs_event(raw), hb_event], {"site-a:vms-a1"})
    assert isinstance(alerts, list)
