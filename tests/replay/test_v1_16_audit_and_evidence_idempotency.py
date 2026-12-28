from datetime import datetime, timedelta, timezone
import os
import pytest

psycopg = pytest.importorskip("psycopg")

from contracts.fusion_event_v1 import EventKind, FusionEventV1, SourceHealth
from fusion_engine.repository import FusionRepository
from fusion_engine.rules.v1_badge_motion import FusedAlertDraft


def _event(seq: int) -> FusionEventV1:
    base = datetime(2026, 12, 28, 10, 0, 0, tzinfo=timezone.utc)
    offset = timedelta(seconds=seq - 200)
    return FusionEventV1(
        site_id="site-gardena-1",
        area_id="lobby-north",
        source_id="pacs-door-1",
        kind=EventKind.ACCESS_CONTROL,
        source_seq=seq,
        event_ts=base + offset,
        ingested_ts=base + offset + timedelta(seconds=1),
        source_health=SourceHealth.OK,
    )


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")
def test_upsert_replay_adds_missing_evidence_without_duplicating_audit_log():
    dsn = os.environ["DATABASE_URL"]
    evt1 = _event(201)
    evt2 = _event(202)
    key1 = evt1.idempotency_key()
    key2 = evt2.idempotency_key()

    initial_draft = FusedAlertDraft(
        alert_id="alert-v1-16-001",
        alert_type="access_anomaly",
        site_id="site-gardena-1",
        area_id="lobby-north",
        correlation_key="corr-v1-16-001",
        rule_id="rule-pacs-burst",
        rule_version="1.0.0",
        incomplete_evidence=False,
        reason_summary="Initial badge burst",
        evidence_keys=(key1,),
    )
    replay_draft = FusedAlertDraft(
        alert_id="alert-v1-16-001",
        alert_type="access_anomaly",
        site_id="site-gardena-1",
        area_id="lobby-north",
        correlation_key="corr-v1-16-001",
        rule_id="rule-pacs-burst",
        rule_version="1.0.0",
        incomplete_evidence=False,
        reason_summary="Replay with second evidence key",
        evidence_keys=(key1, key2),
    )

    with psycopg.connect(dsn) as conn:
        repo = FusionRepository(conn)
        assert repo.record_event(evt1) is True
        assert repo.record_event(evt2) is True

        assert repo.upsert_fused_alert(initial_draft, clip_refs={key1: "s3://clips/e1.mp4"}) is True
        assert repo.upsert_fused_alert(replay_draft, clip_refs={key1: "s3://clips/e1.mp4", key2: "s3://clips/e2.mp4"}) is False

        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM alerts WHERE correlation_key = %s", ("corr-v1-16-001",))
            assert cur.fetchone() == (1,)

            cur.execute("SELECT COUNT(*) FROM alert_evidence WHERE alert_id = %s", ("alert-v1-16-001",))
            assert cur.fetchone() == (2,)

            cur.execute(
                "SELECT COUNT(*) FROM audit_log WHERE target_id = %s AND action = %s",
                ("alert-v1-16-001", "INGEST_ALERT"),
            )
            assert cur.fetchone() == (1,)

        conn.rollback()
