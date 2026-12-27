from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator


class EventKind(str, Enum):
    """Supported physical security source streams."""

    ACCESS_CONTROL = "access_control"
    HEARTBEAT = "heartbeat"
    VIDEO_DETECTION = "video_detection"


class SourceHealth(str, Enum):
    """Reported health state from the upstream adapter."""

    OK = "ok"
    DEGRADED = "degraded"
    STALE = "stale"


class FusionEventV1(BaseModel):
    """Canonical event envelope shared across Kafka topics and adapters."""

    schema_version: str = Field(default="1.0.0", pattern=r"^1\.\d+\.\d+$")
    site_id: str = Field(min_length=1)
    area_id: str = Field(min_length=1)
    source_id: str = Field(min_length=1)
    kind: EventKind
    source_seq: int | None = Field(default=None, ge=0)
    event_ts: datetime
    ingested_ts: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    source_health: SourceHealth = SourceHealth.OK
    payload: dict[str, Any] = Field(default_factory=dict)

    @field_validator("event_ts", "ingested_ts")
    @classmethod
    def ensure_tz_aware(cls, value: datetime) -> datetime:
        """Normalize naive timestamps to UTC."""
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def idempotency_key(self) -> str:
        """Compute a stable SHA-256 key for deduplicating replays and retries."""
        seq_part = str(self.source_seq) if self.source_seq is not None else self.event_ts.isoformat()
        raw = f"{self.schema_version}|{self.site_id}|{self.source_id}|{self.kind.value}|{seq_part}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()