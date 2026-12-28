# fusion_engine/rules/v1_badge_motion.py
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import timedelta

from contracts.fusion_event_v1 import EventKind, FusionEventV1


@dataclass(frozen=True)
class FusedAlertDraft:
    """Immutable candidate alert emitted before PostgreSQL upsert."""

    alert_id: str
    alert_type: str
    site_id: str
    area_id: str
    correlation_key: str
    rule_id: str
    rule_version: str
    incomplete_evidence: bool
    reason_summary: str
    evidence_keys: tuple[str, ...]


class BadgeMotionRuleV1:
    """Correlates an access-control event with a video detection inside a time window."""

    rule_id = "badge_plus_motion"
    version = "1.0.0"

    def __init__(self, window_seconds: int = 30) -> None:
        self.window = timedelta(seconds=window_seconds)  # Max allowed gap using event_ts

    def evaluate(
        self,
        recent_events: list[FusionEventV1],
        stale_sources: set[str],
    ) -> list[FusedAlertDraft]:
        """Return deterministic alert drafts for matching access + vision pairs."""
        # Deduplicate replayed events first so repeated deliveries cannot multiply alerts.
        unique_events = list({event.idempotency_key(): event for event in recent_events}.values())

        access_events = [e for e in unique_events if e.kind == EventKind.ACCESS_CONTROL]
        video_events = [e for e in unique_events if e.kind == EventKind.VIDEO_DETECTION]
        drafts: list[FusedAlertDraft] = []

        for badge in access_events:
            for motion in video_events:
                # Only fuse observations from the same simulated site and physical area.
                if badge.site_id != motion.site_id or badge.area_id != motion.area_id:
                    continue
                if abs(badge.event_ts - motion.event_ts) > self.window:
                    continue

                keys = tuple(sorted([badge.idempotency_key(), motion.idempotency_key()]))
                corr_key = hashlib.sha256(
                    f"{self.rule_id}:{self.version}:{'|'.join(keys)}".encode("utf-8")
                ).hexdigest()
                alert_id = f"ALT-{corr_key[:12]}"

                # Flag incomplete evidence if any expected site feed is currently marked stale.
                incomplete = bool(stale_sources) or (
                    badge.source_health.value != "ok" or motion.source_health.value != "ok"
                )
                reason = (
                    f"Access event ({badge.source_id}) and video detection ({motion.source_id}) "
                    f"correlated within {int(self.window.total_seconds())}s in {badge.area_id}."
                )
                drafts.append(
                    FusedAlertDraft(
                        alert_id=alert_id,
                        alert_type="FUSED_ACCESS_VIDEO",
                        site_id=badge.site_id,
                        area_id=badge.area_id,
                        correlation_key=corr_key,
                        rule_id=self.rule_id,
                        rule_version=self.version,
                        incomplete_evidence=incomplete,
                        reason_summary=reason,
                        evidence_keys=keys,
                    )
                )
        return drafts


def detect_stale_feeds(
    last_heartbeat_age_seconds: dict[str, float],
    threshold_seconds: float = 60.0,
) -> list[FusedAlertDraft]:
    """Emit separate FEED_STALE alerts for sources that stopped sending heartbeats."""
    stale_alerts: list[FusedAlertDraft] = []
    for source_id, age_s in sorted(last_heartbeat_age_seconds.items()):
        if age_s <= threshold_seconds:
            continue
        corr_key = hashlib.sha256(f"heartbeat_silence:{source_id}".encode("utf-8")).hexdigest()
        stale_alerts.append(
            FusedAlertDraft(
                alert_id=f"HLT-{corr_key[:12]}",
                alert_type="FEED_STALE",
                site_id=source_id.split(":")[0] if ":" in source_id else "unknown",
                area_id="site-health",
                correlation_key=corr_key,
                rule_id="heartbeat_silence",
                rule_version="1.0.0",
                incomplete_evidence=True,
                reason_summary=f"Source {source_id} silent for {age_s:.1f}s (threshold {threshold_seconds:.1f}s).",
                evidence_keys=(),
            )
        )
    return stale_alerts