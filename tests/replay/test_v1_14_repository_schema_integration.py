import json
import os
import pytest

psycopg = pytest.importorskip("psycopg")


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")
def test_schema_tables_exist_and_processed_events_dedup_is_idempotent():
    dsn = os.environ["DATABASE_URL"]
    expected_tables = {
        "processed_events",
        "rule_versions",
        "alerts",
        "alert_evidence",
        "audit_log",
    }

    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'public'
                """
            )
            present = {row[0] for row in cur.fetchall()}
            assert expected_tables.issubset(present)

            insert_sql = """
                INSERT INTO processed_events (
                    idempotency_key, site_id, source_id, kind, source_seq,
                    event_ts, ingested_ts, source_health, raw_payload
                )
                VALUES (%s, %s, %s, %s, %s, NOW(), NOW(), %s, %s::jsonb)
                ON CONFLICT (idempotency_key) DO NOTHING
            """
            params = (
                "v1-14-probe-key-1",
                "site-1",
                "pacs-1",
                "pacs_event",
                1,
                "healthy",
                json.dumps({"probe": True}),
            )
            cur.execute(insert_sql, params)
            cur.execute(insert_sql, params)
            cur.execute(
                "SELECT COUNT(*) FROM processed_events WHERE idempotency_key = %s",
                ("v1-14-probe-key-1",),
            )
            assert cur.fetchone() == (1,)
        conn.rollback()
