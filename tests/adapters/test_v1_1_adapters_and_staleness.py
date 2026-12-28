"""Unit tests for v1.1.0 PACS, heartbeat, and feed staleness helpers."""

from datetime import datetime, timedelta, timezone

import pytest

from adapters.access_control_adapter import normalize_pacs_record
from adapters.heartbeat_adapter import build_heartbeat_event
from fusion_engine.staleness import collect_stale_feeds, is_feed_stale


def test_normalize_pacs_record_normalizes_utc_and_seq() -> None:
    raw = {
        "site_id": "site-a",
        "door_id": "door-north-01",
        "reader_id": "pacs-a1",
        "seq": "101",
        "timestamp": "2026-12-28T08:00:00Z",
        "badge_status": "GRANTED",
        "credential_id": "cred-9",
    }

    normalized = normalize_pacs_record(raw)

    assert normalized["site_id"] == "site-a"
    assert normalized["area_id"] == "door-north-01"
    assert normalized["source_id"] == "pacs-a1"
    assert normalized["kind"] == "ACCESS_CONTROL"
    assert normalized["source_seq"] == 101
    assert normalized["event_ts"] == "2026-12-28T08:00:00+00:00"
    assert normalized["payload"]["badge_status"] == "granted"


def test_build_heartbeat_event_defaults_to_utc() -> None:
    ts = datetime(2026, 12, 28, 7, 55, 0, tzinfo=timezone.utc)
    hb = build_heartbeat_event("site-b", "hb-b1", source_seq=4, event_ts=ts, clock_drift_ms=12.5)

    assert hb["kind"] == "HEARTBEAT"
    assert hb["source_seq"] == 4
    assert hb["event_ts"] == "2026-12-28T07:55:00+00:00"
    assert hb["payload"]["clock_drift_ms"] == 12.5


def test_staleness_detection_and_collection() -> None:
    now = datetime(2026, 12, 28, 8, 0, 0, tzinfo=timezone.utc)
    assert is_feed_stale(now - timedelta(seconds=61), now, 60.0) is True
    assert is_feed_stale(now - timedelta(seconds=30), now, 60.0) is False

    stale = collect_stale_feeds(
        {"site-b:vms-b1": 125.0, "site-a:pacs-a1": 5.0},
        threshold_seconds=60.0,
    )
    assert stale == [
        {
            "alert_type": "FEED_STALE",
            "source_key": "site-b:vms-b1",
            "age_seconds": 125.0,
            "threshold_seconds": 60.0,
        }
    ]


def test_normalize_pacs_record_rejects_negative_seq() -> None:
    with pytest.raises(ValueError):
        normalize_pacs_record(
            {
                "site_id": "site-a",
                "source_id": "pacs-a1",
                "source_seq": -1,
                "event_ts": "2026-12-28T08:00:00Z",
            }
        )
