from __future__ import annotations

import json
from typing import Any

import psycopg

from contracts.fusion_event_v1 import FusionEventV1
from fusion_engine.rules.v1_badge_motion import FusedAlertDraft


class FusionRepository:
    """Transactional PostgreSQL persistence layer for events, alerts, and audits."""

    def __init__(self, conn: psycopg.Connection[Any]) -> None:
        self.conn = conn  # Caller or consumer controls commit/rollback boundaries.

    def record_event(self, event: FusionEventV1) -> bool:
        """Persist an event once; returns True if newly inserted, False if duplicate."""
        sql = """
        INSERT INTO processed_events (
            idempotency_key, site_id, source_id, kind, source_seq,
            event_ts, ingested_ts, source_health, raw_payload
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
        ON CONFLICT (idempotency_key) DO NOTHING
        RETURNING idempotency_key
        """
        params = (
            event.idempotency_key(),                                # Deterministic SHA-256 dedup key
            event.site_id,
            event.source_id,
            event.kind.value,
            event.source_seq,
            event.event_ts,
            event.ingested_ts,
            event.source_health.value,
            json.dumps(event.model_dump(mode="json")),                # Store canonical JSON payload
        )
        with self.conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchone() is not None                         # False means replay already existed

    def upsert_fused_alert(
        self,
        draft: FusedAlertDraft,
        clip_refs: dict[str, str] | None = None,
        actor: str = "fusion-engine",
    ) -> bool:
        """Insert a fused alert once by correlation_key and attach its evidence links."""
        clip_refs = clip_refs or {}
        insert_alert_sql = """
        INSERT INTO alerts (
            alert_id, alert_type, site_id, area_id, correlation_key,
            rule_id, rule_version, incomplete_evidence, reason_summary
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (correlation_key) DO NOTHING
        RETURNING alert_id
        """
        with self.conn.cursor() as cur:
            cur.execute(
                insert_alert_sql,
                (
                    draft.alert_id,
                    draft.alert_type,
                    draft.site_id,
                    draft.area_id,
                    draft.correlation_key,
                    draft.rule_id,
                    draft.rule_version,
                    draft.incomplete_evidence,
                    draft.reason_summary,
                ),
            )
            inserted = cur.fetchone() is not None

            # Link every contributing event key even if the alert already existed (idempotent).
            for key in draft.evidence_keys:
                cur.execute(
                    """
                    INSERT INTO alert_evidence (alert_id, event_idempotency_key, clip_ref)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (alert_id, event_idempotency_key) DO NOTHING
                    """,
                    (draft.alert_id, key, clip_refs.get(key)),
                )

            if inserted:
                # Record creation once in the append-only audit log.
                cur.execute(
                    """
                    INSERT INTO audit_log (actor, action, target_id, details)
                    VALUES (%s, %s, %s, %s::jsonb)
                    """,
                    (
                        actor,
                        "INGEST_ALERT",
                        draft.alert_id,
                        json.dumps(
                            {
                                "correlation_key": draft.correlation_key,
                                "rule_version": draft.rule_version,
                                "incomplete_evidence": draft.incomplete_evidence,
                            }
                        ),
                    ),
                )
        return inserted