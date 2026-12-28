import os
import pytest

psycopg = pytest.importorskip("psycopg")


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")
def test_postgres_service_accepts_connections_and_idempotent_temp_insert():
    dsn = os.environ["DATABASE_URL"]
    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
            assert cur.fetchone() == (1,)

            cur.execute(
                """
                CREATE TEMP TABLE IF NOT EXISTS ci_idempotency_probe (
                    event_key TEXT PRIMARY KEY,
                    payload TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                INSERT INTO ci_idempotency_probe (event_key, payload)
                VALUES (%s, %s)
                ON CONFLICT (event_key) DO NOTHING
                """,
                ("evt-001", "first"),
            )
            cur.execute(
                """
                INSERT INTO ci_idempotency_probe (event_key, payload)
                VALUES (%s, %s)
                ON CONFLICT (event_key) DO NOTHING
                """,
                ("evt-001", "duplicate"),
            )
            cur.execute("SELECT COUNT(*), MIN(payload) FROM ci_idempotency_probe WHERE event_key = %s", ("evt-001",))
            row = cur.fetchone()
            assert row == (1, "first")
        conn.rollback()
