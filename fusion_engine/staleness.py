"""Feed staleness detector stub for isolating FEED_STALE gaps from detections."""

from __future__ import annotations

from datetime import datetime


def is_feed_stale(last_seen_ts: datetime, now_ts: datetime, max_age_seconds: float) -> bool:
    """Return True when telemetry age exceeds max_age_seconds."""
    return (now_ts - last_seen_ts).total_seconds() > max_age_seconds