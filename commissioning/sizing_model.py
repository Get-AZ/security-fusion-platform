from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SizingInputs:
    """Measured or target telemetry parameters for two-site commissioning."""

    site_count: int = 2
    events_per_second_per_site: float = 15.0
    avg_event_bytes: int = 900
    kafka_replication_factor: int = 1
    retention_days: int = 30
    clip_ref_mb_per_alert: float = 4.0
    alerts_per_hour_per_site: float = 6.0
    peak_burst_multiplier: float = 3.0


@dataclass(frozen=True)
class SizingReport:
    """Calculated storage and network capacity estimates."""

    total_eps: float
    peak_eps: float
    daily_event_gb: float
    retention_event_gb: float
    retention_clip_gb: float
    steady_wan_mbps: float
    peak_wan_mbps: float


def compute_sizing(inputs: SizingInputs) -> SizingReport:
    """Compute storage and WAN egress estimates from input telemetry rates."""
    seconds_per_day = 86_400.0
    bytes_per_gb = 1_000_000_000.0

    total_eps = inputs.site_count * inputs.events_per_second_per_site
    peak_eps = total_eps * inputs.peak_burst_multiplier

    daily_event_bytes = total_eps * seconds_per_day * inputs.avg_event_bytes * inputs.kafka_replication_factor
    daily_event_gb = daily_event_bytes / bytes_per_gb
    retention_event_gb = daily_event_gb * inputs.retention_days

    daily_alerts = inputs.site_count * inputs.alerts_per_hour_per_site * 24.0
    retention_clip_gb = (daily_alerts * inputs.clip_ref_mb_per_alert * inputs.retention_days) / 1000.0

    steady_wan_mbps = (total_eps * inputs.avg_event_bytes * 8.0) / 1_000_000.0
    peak_wan_mbps = (peak_eps * inputs.avg_event_bytes * 8.0) / 1_000_000.0

    return SizingReport(
        total_eps=round(total_eps, 2),
        peak_eps=round(peak_eps, 2),
        daily_event_gb=round(daily_event_gb, 3),
        retention_event_gb=round(retention_event_gb, 2),
        retention_clip_gb=round(retention_clip_gb, 2),
        steady_wan_mbps=round(steady_wan_mbps, 3),
        peak_wan_mbps=round(peak_wan_mbps, 3),
    )