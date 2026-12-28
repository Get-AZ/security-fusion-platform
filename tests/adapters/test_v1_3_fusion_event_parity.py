"""Parity and idempotency checks for FusionEventV1 adapter helpers."""

from datetime import datetime, timezone

from adapters.access_control_adapter import normalize_pacs_event, normalize_pacs_record
from adapters.heartbeat_adapter import build_heartbeat_event, build_heartbeat_fusion_event
from contracts.fusion_event_v1 import EventKind, SourceHealth
from fusion_engine.rules.v1_badge_motion import BadgeMotionRuleV1


def test_pacs_and_heartbeat_fusion_event_parity_and_dedup() -> None:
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

    pacs_dict = normalize_pacs_record(raw)
    pacs_event = normalize_pacs_event(raw)
    assert pacs_dict["kind"] == "ACCESS_CONTROL"
    assert pacs_event.kind == EventKind.ACCESS_CONTROL
    assert pacs_event.source_health == SourceHealth.OK

    hb_dict = build_heartbeat_event("site-a", "hb-a1", area_id="lobby", source_seq=11, event_ts=ts)
    hb_event = build_heartbeat_fusion_event("site-a", "hb-a1", area_id="lobby", source_seq=11, event_ts=ts)
    assert hb_dict["kind"] == "HEARTBEAT"
    assert hb_event.kind == EventKind.HEARTBEAT
    assert pacs_event.idempotency_key() == normalize_pacs_event(raw).idempotency_key()

    rule = BadgeMotionRuleV1(window_seconds=60)
    duplicate_events = [pacs_event, normalize_pacs_event(raw), hb_event]
    alerts = rule.evaluate(duplicate_events, set())
    assert alerts == []
