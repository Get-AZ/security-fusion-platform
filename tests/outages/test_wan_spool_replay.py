from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from contracts.fusion_event_v1 import EventKind, FusionEventV1
from site_buffer.outbox_spool import SqliteOutboxSpool


def _make_event(seq: int, offset_s: int, kind: EventKind = EventKind.ACCESS_CONTROL) -> FusionEventV1:
    """Build a deterministic site-b event for outage spool testing."""
    base = datetime(2026, 12, 26, 19, 0, 0, tzinfo=timezone.utc)
    return FusionEventV1(
        site_id="site-b",
        area_id="gate-east-02",
        source_id="pacs-b1" if kind == EventKind.ACCESS_CONTROL else "vms-b1",
        kind=kind,
        source_seq=seq,
        event_ts=base + timedelta(seconds=offset_s),
        payload={"seq": seq},
    )


def test_wan_outage_buffers_retries_and_replays_after_restart(tmp_path: Path) -> None:
    """Failed WAN flushes must preserve events across spool reopen and replay in order."""
    db_file = tmp_path / "site_b_spool.db"
    spool = SqliteOutboxSpool(db_file)

    ev_badge = _make_event(seq=10, offset_s=0, kind=EventKind.ACCESS_CONTROL)
    ev_video = _make_event(seq=20, offset_s=5, kind=EventKind.VIDEO_DETECTION)

    assert spool.enqueue(ev_badge) is True
    assert spool.enqueue(ev_video) is True
    assert spool.enqueue(ev_badge) is False                     # Duplicate enqueue is suppressed

    # Simulate WAN outage: publisher raises ConnectionError.
    def failing_publish(_: list[FusionEventV1]) -> None:
        raise ConnectionError("WAN link down")

    with pytest.raises(ConnectionError):
        spool.flush(failing_publish)

    stats_down = spool.stats(now=ev_video.event_ts + timedelta(seconds=90))
    assert stats_down.pending_count == 2
    assert stats_down.total_attempts == 2
    assert stats_down.oldest_pending_age_seconds == pytest.approx(95.0)
    spool.close()

    # Simulate site process restart after WAN recovery.
    reopened = SqliteOutboxSpool(db_file)
    published_seqs: list[int] = []

    def healthy_publish(batch: list[FusionEventV1]) -> None:
        published_seqs.extend(ev.source_seq or -1 for ev in batch)

    flushed = reopened.flush(healthy_publish)
    stats_up = reopened.stats()

    assert flushed == 2
    assert published_seqs == [10, 20]                         # Deterministic event_ts / source_seq order
    assert stats_up.pending_count == 0
    assert stats_up.delivered_count == 2
    reopened.close()