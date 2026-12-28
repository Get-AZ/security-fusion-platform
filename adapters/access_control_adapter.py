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
