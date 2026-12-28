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

            cur.execute(
                """
                INSERT INTO processed_events (event_id, source, event_seq)
                VALUES (%s, %s, %s)
                ON CONFLICT DO NOTHING
                """,
                ("v1-14-probe-evt-1", "pacs", 1),
            )
            cur.execute(
                """
                INSERT INTO processed_events (event_id, source, event_seq)
                VALUES (%s, %s, %s)
                ON CONFLICT DO NOTHING
                """,
                ("v1-14-probe-evt-1", "pacs", 1),
            )
            cur.execute(
                "SELECT COUNT(*) FROM processed_events WHERE event_id = %s",
                ("v1-14-probe-evt-1",),
            )
            assert cur.fetchone() == (1,)
        conn.rollback()
