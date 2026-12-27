from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from contracts.fusion_event_v1 import FusionEventV1


@dataclass(frozen=True)
class SpoolStats:
    """Operational snapshot of the site-local outbox queue."""

    pending_count: int
    delivered_count: int
    total_attempts: int
    oldest_pending_age_seconds: float | None


class SqliteOutboxSpool:
    """Durable SQLite WAL outbox for buffering site events during WAN outages."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path))
        self._conn.row_factory = sqlite3.Row
        self._configure_and_init_schema()

    def _configure_and_init_schema(self) -> None:
        """Enable WAL mode for crash safety and create the spool table if absent."""
        with self._conn:
            self._conn.execute("PRAGMA journal_mode=WAL;")           # Survives abrupt process kills
            self._conn.execute("PRAGMA synchronous=FULL;")          # Fsyncs commits for durability
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS outbox_events (
                    idempotency_key TEXT PRIMARY KEY,
                    site_id         TEXT NOT NULL,
                    source_id       TEXT NOT NULL,
                    source_seq      INTEGER,
                    event_ts        TEXT NOT NULL,
                    payload_json    TEXT NOT NULL,
                    status          TEXT NOT NULL DEFAULT 'PENDING', -- PENDING | DELIVERED
                    attempts        INTEGER NOT NULL DEFAULT 0,
                    last_error      TEXT,
                    queued_at       TEXT NOT NULL,
                    delivered_at    TEXT
                );
                """
            )
            self._conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_outbox_pending_order
                ON outbox_events (status, event_ts, source_seq, idempotency_key);
                """
            )

    def enqueue(self, event: FusionEventV1) -> bool:
        """Persist an event locally; returns True if newly queued, False if duplicate."""
        key = event.idempotency_key()                               # Matches FusionConsumerWorker dedup key
        payload_json = json.dumps(event.model_dump(mode="json"))
        queued_at = datetime.now(timezone.utc).isoformat()
        with self._conn:
            cur = self._conn.execute(
                """
                INSERT OR IGNORE INTO outbox_events (
                    idempotency_key, site_id, source_id, source_seq,
                    event_ts, payload_json, status, queued_at
                )
                VALUES (?, ?, ?, ?, ?, ?, 'PENDING', ?);
                """,
                (
                    key,
                    event.site_id,
                    event.source_id,
                    event.source_seq,
                    event.event_ts.isoformat(),
                    payload_json,
                    queued_at,
                ),
            )
            return cur.rowcount > 0

    def peek_pending(self, limit: int = 100) -> list[tuple[str, FusionEventV1]]:
        """Return up to `limit` pending events in deterministic replay order."""
        rows = self._conn.execute(
            """
            SELECT idempotency_key, payload_json
            FROM outbox_events
            WHERE status = 'PENDING'
            ORDER BY event_ts ASC, COALESCE(source_seq, -1) ASC, idempotency_key ASC
            LIMIT ?;
            """,
            (limit,),
        ).fetchall()
        # Re-validate on replay so corrupted spool rows cannot poison Kafka topics.
        return [(row["idempotency_key"], FusionEventV1.model_validate_json(row["payload_json"])) for row in rows]

    def mark_delivered(self, keys: list[str]) -> int:
        """Mark acknowledged idempotency keys as DELIVERED."""
        if not keys:
            return 0
        delivered_at = datetime.now(timezone.utc).isoformat()
        placeholders = ",".join("?" for _ in keys)
        with self._conn:
            cur = self._conn.execute(
                f"""
                UPDATE outbox_events
                SET status = 'DELIVERED', delivered_at = ?
                WHERE idempotency_key IN ({placeholders}) AND status = 'PENDING';
                """,
                [delivered_at, *keys],
            )
            return cur.rowcount

    def record_failure(self, keys: list[str], error: str) -> None:
        """Increment attempt counters and save the last WAN/broker error."""
        if not keys:
            return
        placeholders = ",".join("?" for _ in keys)
        with self._conn:
            self._conn.execute(
                f"""
                UPDATE outbox_events
                SET attempts = attempts + 1, last_error = ?
                WHERE idempotency_key IN ({placeholders}) AND status = 'PENDING';
                """,
                [error[:500], *keys],
            )

    def flush(
        self,
        publish_batch: Callable[[list[FusionEventV1]], None],
        batch_size: int = 100,
    ) -> int:
        """Drain pending events in batches; keeps rows PENDING if publish_batch raises."""
        total_flushed = 0
        while True:
            batch = self.peek_pending(limit=batch_size)
            if not batch:
                break
            keys = [k for k, _ in batch]
            events = [ev for _, ev in batch]
            try:
                publish_batch(events)                               # Caller sends to Kafka/transport
            except Exception as exc:
                self.record_failure(keys, str(exc))                 # Preserve for retry on next reconnect
                raise
            total_flushed += self.mark_delivered(keys)
        return total_flushed

    def stats(self, now: datetime | None = None) -> SpoolStats:
        """Compute queue depth, delivery counts, attempts, and oldest unsent age."""
        now_utc = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        row = self._conn.execute(
            """
            SELECT
                SUM(CASE WHEN status = 'PENDING' THEN 1 ELSE 0 END) AS pending_count,
                SUM(CASE WHEN status = 'DELIVERED' THEN 1 ELSE 0 END) AS delivered_count,
                COALESCE(SUM(attempts), 0) AS total_attempts,
                MIN(CASE WHEN status = 'PENDING' THEN event_ts END) AS oldest_pending_ts
            FROM outbox_events;
            """
        ).fetchone()
        pending = int(row["pending_count"] or 0)
        delivered = int(row["delivered_count"] or 0)
        attempts = int(row["total_attempts"] or 0)
        oldest_age: float | None = None
        if row["oldest_pending_ts"]:
            oldest_dt = datetime.fromisoformat(row["oldest_pending_ts"]).astimezone(timezone.utc)
            oldest_age = max(0.0, (now_utc - oldest_dt).total_seconds())
        return SpoolStats(
            pending_count=pending,
            delivered_count=delivered,
            total_attempts=attempts,
            oldest_pending_age_seconds=oldest_age,
        )

    def close(self) -> None:
        """Close the underlying SQLite connection."""
        self._conn.close()