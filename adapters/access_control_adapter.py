"""Access-control (PACS) telemetry adapter for FusionEventV1 normalization."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def _parse_utc_timestamp(value: Any) -> str:
    if isinstance(value, datetime):
        dt = value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(float(value), tz=timezone.utc).isoformat()
    if isinstance(value, str) and value.strip():
        normalized = value.strip().replace("Z", "+00:00")
        dt = datetime.fromisoformat(normalized)
        dt = dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    raise ValueError("PACS record requires a valid event_ts or timestamp.")


def normalize_pacs_record(raw: dict[str, Any]) -> dict[str, Any]:
    """Normalize a raw badge-reader payload into a FusionEventV1-compatible dict."""
    site_id = str(raw["site_id"]).strip()
    area_id = str(raw.get("area_id") or raw.get("door_id") or "unknown").strip()
    source_id = str(raw.get("source_id") or raw.get("reader_id") or "pacs-unknown").strip()

    if not site_id:
        raise ValueError("PACS record requires a non-empty site_id.")

    raw_seq = raw.get("source_seq", raw.get("seq", 0))
    source_seq = int(raw_seq)
    if source_seq < 0:
        raise ValueError("PACS source_seq must be non-negative.")

    raw_ts = raw.get("event_ts", raw.get("timestamp"))
    event_ts = _parse_utc_timestamp(raw_ts)

    badge_status = str(raw.get("badge_status") or raw.get("status") or "unknown").strip().lower()
    source_health = str(raw.get("source_health") or "ok").strip().lower()

    payload: dict[str, Any] = {
        "badge_status": badge_status,
        "credential_id": raw.get("credential_id"),
        "direction": raw.get("direction", "entry"),
    }
    if "raw_event_id" in raw:
        payload["raw_event_id"] = raw["raw_event_id"]

    return {
        "site_id": site_id,
        "area_id": area_id,
        "source_id": source_id,
        "kind": "ACCESS_CONTROL",
        "source_seq": source_seq,
        "event_ts": event_ts,
        "source_health": source_health,
        "payload": payload,
    }

from contracts.fusion_event_v1 import EventKind, FusionEventV1, SourceHealth


def _parse_source_health(value: object) -> SourceHealth:
    if isinstance(value, SourceHealth):
        return value
    if isinstance(value, str):
        normalized = value.strip().upper()
        if normalized in SourceHealth.__members__:
            return SourceHealth[normalized]
    return SourceHealth.OK


def normalize_pacs_event(raw: dict[str, object]) -> FusionEventV1:
    """Validate a raw badge-reader payload into a FusionEventV1 model."""
    record = normalize_pacs_record(raw)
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
            "area_id": record.get("area_id", "edge-ops"),
            "source_id": record["source_id"],
            "kind": EventKind.ACCESS_CONTROL,
            "source_seq": record.get("source_seq"),
            "event_ts": record["event_ts"],
            "ingested_ts": record.get("ingested_ts", record["event_ts"]),
            "source_health": _parse_source_health(record.get("source_health")),
            "payload": payload,
        }
    )
