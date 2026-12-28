from datetime import datetime, timezone
import os
import pytest

psycopg = pytest.importorskip("psycopg")

from contracts.fusion_event_v1 import EventKind, FusionEventV1, SourceHealth
from fusion_engine.repository import FusionRepository
from fusion_engine.rules.v1_badge_motion import FusedAlertDraft


def _build_event() -> FusionEventV1:
    return FusionEventV1(
        site_id="site-gardena-1",
        area_id="lobby-north",
        source_id="pacs-door-1",
        kind=EventKind.ACCESS_CONTROL,
        source_seq=101,
        event_ts=datetime(2026, 12, 28, 10, 0, 0, tzinfo=timezone.utc),
        ingested_ts=datetime(2026, 12, 28, 10, 0, 1, tzinfo=timezone.utc),
        source_health=SourceHealth.OK,
    )


def _build_draft(evidence_key: str) -> FusedAlertDraft:
    return FusedAlertDraft(
        alert_id="alert-v1-15-001",
        alert_type="access_anomaly",
        site_id="site-gardena-1",
        area_id="lobby-north",
        correlation_key="corr-v1-15-001",
        rule_id="rule-pacs-burst",
        rule_version="1.0.0",
        incomplete_evidence=False,
        reason_summary="Repeated badge reads in integration test",
        evidence_keys=[evidence_key],
    )


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")
def test_repository_record_event_and_upsert_fused_alert_idempotent():
    dsn = os.environ["DATABASE_URL"]
    event = _build_event()
    key = event.idempotency_key()
    draft = _build_draft(evidence_key=key)

    with psycopg.connect(dsn) as conn:
        repo = FusionRepository(conn)

        assert repo.record_event(event) is True
        assert repo.record_event(event) is False

        assert repo.upsert_fused_alert(draft, clip_refs={key: "s3://clips/v1-15.mp4"}) is True
        assert repo.upsert_fused_alert(draft, clip_refs={key: "s3://clips/v1-15.mp4"}) is False

        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) FROM processed_events WHERE idempotency_key = %s",
                (key,),
            )
            assert cur.fetchone() == (1,)

            cur.execute(
                "SELECT COUNT(*) FROM alerts WHERE correlation_key = %s",
                (draft.correlation_key,),
            )
            assert cur.fetchone() == (1,)

            cur.execute(
                "SELECT COUNT(*) FROM alert_evidence WHERE alert_id = %s",
                (draft.alert_id,),
            )
            assert cur.fetchone() == (1,)

            cur.execute(
                "SELECT COUNT(*) FROM audit_log WHERE target_id = %s AND action = %s",
                (draft.alert_id, "INGEST_ALERT"),
            )
            assert cur.fetchone() == (1,)

        conn.rollback()
