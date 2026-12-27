"""Edge heartbeat adapter stub for site connectivity and clock-drift reporting."""

from __future__ import annotations


def build_heartbeat_event(site_id: str, source_id: str) -> dict:
    """Construct a heartbeat telemetry payload for a simulated or physical site."""
    raise NotImplementedError("Heartbeat adapter is planned for v1.1.0.")