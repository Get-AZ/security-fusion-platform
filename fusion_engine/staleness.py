"""Feed staleness detector for isolating FEED_STALE gaps from detections."""

from __future__ import annotations

from datetime import datetime


def is_feed_stale(last_seen_ts: datetime, now_ts: datetime, max_age_seconds: float) -> bool:
    """Return True when telemetry age exceeds max_age_seconds."""
    if max_age_seconds < 0:
        raise ValueError("max_age_seconds must be non-negative.")
    return (now_ts - last_seen_ts).total_seconds() > max_age_seconds


def collect_stale_feeds(
    ages_seconds: dict[str, float],
    threshold_seconds: float = 60.0,
) -> list[dict[str, object]]:
    """Return FEED_STALE isolation records for sources exceeding threshold_seconds."""
    if threshold_seconds < 0:
        raise ValueError("threshold_seconds must be non-negative.")

    stale_records: list[dict[str, object]] = []
    for source_key in sorted(ages_seconds):
        age = float(ages_seconds[source_key])
        if age > threshold_seconds:
            stale_records.append(
                {
                    "alert_type": "FEED_STALE",
                    "source_key": source_key,
                    "age_seconds": age,
                    "threshold_seconds": float(threshold_seconds),
                }
            )
    return stale_records
