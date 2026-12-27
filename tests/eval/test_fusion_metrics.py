from __future__ import annotations

from datetime import datetime, timedelta, timezone

from adapters.vision_adapter import StagedDetection, VisionAdapter
from commissioning.sizing_model import SizingInputs, compute_sizing
from contracts.fusion_event_v1 import EventKind, FusionEventV1
from fusion_engine.rules.v1_badge_motion import BadgeMotionRuleV1


def test_vision_adapter_and_fusion_reduces_nuisance_alerts() -> None:
    """Fusing badge + motion suppresses standalone nuisance detections outside windows."""
    base_ts = datetime(2026, 12, 26, 20, 0, 0, tzinfo=timezone.utc)
    adapter = VisionAdapter(site_id="site-a", area_id="door-north-01", source_id="vms-a1")

    detections = [
        StagedDetection(1, base_ts + timedelta(seconds=5), "person", 0.95, "s3://clips/1.mp4"),
        StagedDetection(2, base_ts + timedelta(minutes=10), "shadow", 0.55, "s3://clips/2.mp4"),
    ]
    video_events = [adapter.to_event(d) for d in detections]
    assert [e.source_seq for e in video_events] == [1, 2]

    badge = FusionEventV1(
        site_id="site-a",
        area_id="door-north-01",
        source_id="pacs-a1",
        kind=EventKind.ACCESS_CONTROL,
        source_seq=10,
        event_ts=base_ts,
        payload={"badge_status": "granted"},
    )

    rule = BadgeMotionRuleV1(window_seconds=30)
    fused = rule.evaluate([badge, *video_events], stale_sources=set())

    # Un-fused video stream had 2 detections; fused rule emits 1 correlated alert.
    assert len(video_events) == 2
    assert len(fused) == 1
    assert fused[0].alert_type == "FUSED_ACCESS_VIDEO"


def test_sizing_model_scales_with_sites_and_retention() -> None:
    """Sizing report should scale linearly with site count and retention days."""
    report = compute_sizing(
        SizingInputs(
            site_count=2,
            events_per_second_per_site=10.0,
            avg_event_bytes=1000,
            retention_days=30,
            alerts_per_hour_per_site=4.0,
            clip_ref_mb_per_alert=5.0,
        )
    )
    assert report.total_eps == 20.0
    assert report.peak_eps == 60.0
    assert report.daily_event_gb == 1.728
    assert report.retention_event_gb == 51.84
    assert report.retention_clip_gb == 28.8