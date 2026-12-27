from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from contracts.fusion_event_v1 import EventKind, FusionEventV1, SourceHealth


@dataclass(frozen=True)
class StagedDetection:
    """Single detection emitted by a staged VMS/analytics run."""

    frame_index: int
    event_ts: datetime
    label: str
    confidence: float
    clip_ref: str
    track_id: str | None = None


class VisionAdapter:
    """Normalizes staged video analytics detections into FusionEventV1 messages."""

    def __init__(self, site_id: str, area_id: str, source_id: str) -> None:
        self.site_id = site_id
        self.area_id = area_id
        self.source_id = source_id
        self._next_seq = 1                                  # Monotonic per-adapter sequence counter

    def to_event(
        self,
        detection: StagedDetection,
        health: SourceHealth = SourceHealth.OK,
    ) -> FusionEventV1:
        """Convert one staged detection into a schema-validated FusionEventV1."""
        seq = self._next_seq
        self._next_seq += 1                                 # Advance only after building sequence number
        event_ts = (
            detection.event_ts.replace(tzinfo=timezone.utc)
            if detection.event_ts.tzinfo is None
            else detection.event_ts.astimezone(timezone.utc)
        )
        return FusionEventV1(
            site_id=self.site_id,
            area_id=self.area_id,
            source_id=self.source_id,
            kind=EventKind.VIDEO_DETECTION,
            source_seq=seq,
            event_ts=event_ts,
            source_health=health,
            payload={
                "frame_index": detection.frame_index,
                "label": detection.label,
                "confidence": detection.confidence,
                "clip_ref": detection.clip_ref,
                "track_id": detection.track_id,
            },
        )