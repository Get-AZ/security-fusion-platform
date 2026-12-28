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

from contracts.fusion_event_v1 import EventKind, FusionEventV1, SourceHealth


def _parse_heartbeat_health(value: object) -> SourceHealth:
    if isinstance(value, SourceHealth):
        return value
    if isinstance(value, str):
        normalized = value.strip().upper()
        if normalized in SourceHealth.__members__:
            return SourceHealth[normalized]
    return SourceHealth.OK


def build_heartbeat_fusion_event(
    site_id: str,
    source_id: str,
    *,
    area_id: str = "edge-ops",
    source_seq: int = 0,
    event_ts: datetime | None = None,
    clock_drift_ms: float = 0.0,
    source_health: str = "ok",
) -> FusionEventV1:
    """Build a schema-validated FusionEventV1 heartbeat message."""
    record = build_heartbeat_event(
        site_id,
        source_id,
        area_id=area_id,
        source_seq=source_seq,
        event_ts=event_ts,
        clock_drift_ms=clock_drift_ms,
        source_health=source_health,
    )
    payload = {
        k: v
        for k, v in record.items()
        if k
        not in {
            "schema_version",
            "site_id",
            "area_id",
            "source_id",
            "kind",
            "source_seq",
            "event_ts",
            "ingested_ts",
            "source_health",
        }
    }
    return FusionEventV1.model_validate(
        {
            "schema_version": record.get("schema_version") or "1.0.0",
            "site_id": record["site_id"],
            "area_id": record.get("area_id", area_id),
            "source_id": record["source_id"],
            "kind": EventKind.HEARTBEAT,
            "source_seq": record.get("source_seq", source_seq),
            "event_ts": record["event_ts"],
            "ingested_ts": record.get("ingested_ts", record["event_ts"]),
            "source_health": _parse_heartbeat_health(record.get("source_health", source_health)),
            "payload": payload,
        }
    )
