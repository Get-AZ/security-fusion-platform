"""Edge heartbeat adapter for site connectivity and clock-drift reporting."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def build_heartbeat_event(
    site_id: str,
    source_id: str,
    *,
    area_id: str = "edge-ops",
    source_seq: int = 0,
    event_ts: datetime | None = None,
    clock_drift_ms: float = 0.0,
    source_health: str = "ok",
) -> dict[str, Any]:
    """Construct a heartbeat telemetry payload for a simulated or physical site."""
    clean_site = site_id.strip()
    clean_source = source_id.strip()
    if not clean_site or not clean_source:
        raise ValueError("site_id and source_id must be non-empty.")

    ts = event_ts if event_ts is not None else datetime.now(timezone.utc)
    ts_utc = ts if ts.tzinfo is not None else ts.replace(tzinfo=timezone.utc)

    return {
        "site_id": clean_site,
        "area_id": area_id.strip() or "edge-ops",
        "source_id": clean_source,
        "kind": "HEARTBEAT",
        "source_seq": int(source_seq),
        "event_ts": ts_utc.astimezone(timezone.utc).isoformat(),
        "source_health": source_health.strip().lower() or "ok",
        "payload": {
            "status": "alive",
            "clock_drift_ms": float(clock_drift_ms),
        },
    }
