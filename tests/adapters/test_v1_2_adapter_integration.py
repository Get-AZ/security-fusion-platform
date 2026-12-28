"""Integration checks for v1.2.0 adapter normalization, heartbeats, and staleness."""

from datetime import datetime, timezone

from adapters.access_control_adapter import normalize_pacs_record
from adapters.heartbeat_adapter import build_heartbeat_event
from fusion_engine.staleness import collect_stale_feeds


def test_adapter_outputs_and_staleness_isolation() -> None:
    ts = datetime(2026, 12, 28, 8, 0, 0, tzinfo=timezone.utc)

    pacs = normalize_pacs_record(
        {
            "site_id": "site-a",
            "area_id": "lobby",
            "source_id": "pacs-a1",
            "source_seq": 10,
            "event_ts": ts,
            "badge_status": "GRANTED",
            "credential_id": "cred-42",
        }
    )
    heartbeat = build_heartbeat_event(
        "site-a",
        "hb-a1",
        area_id="lobby",
        source_seq=11,
        event_ts=ts,
        clock_drift_ms=3.2,
    )
    stale = collect_stale_feeds(
        {"site-a:pacs-a1": 4.0, "site-a:vms-a1": 180.0},
        threshold_seconds=60.0,
    )

    assert pacs["kind"] == "ACCESS_CONTROL"
    assert heartbeat["kind"] == "HEARTBEAT"
    assert heartbeat["source_seq"] > pacs["source_seq"]
    assert [item["source_key"] for item in stale] == ["site-a:vms-a1"]
    assert stale[0]["alert_type"] == "FEED_STALE"
