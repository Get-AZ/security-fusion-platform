"""Access-control (PACS) telemetry adapter stub for FusionEventV1 normalization."""

from __future__ import annotations


def normalize_pacs_record(raw: dict) -> dict:
    """Normalize a raw badge-reader payload into a FusionEventV1-compatible dict."""
    raise NotImplementedError("PACS adapter normalization is planned for v1.1.0.")