from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any

from contracts.fusion_event_v1 import EventKind, FusionEventV1
from fusion_engine.consumer import FusionConsumerConfig, FusionConsumerWorker
from fusion_engine.repository import FusionRepository


class _FakeCursor:
    """Minimal DB cursor recording SQL calls and enforcing PK/UNIQUE constraints."""

    def __init__(self, store: dict[str, Any]) -> None:
        self.store = store
        self._last_result: list[tuple[Any, ...]] = []

    def __enter__(self) -> "_FakeCursor":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        return None

    def execute(self, sql: str, params: tuple[Any, ...] | None = None) -> None:
        params = params or ()
        normalized = " ".join(sql.split())

        if "INSERT INTO processed_events" in normalized:
            key = params[0]
            if key in self.store["processed_events"]:
                self._last_result = []                      # Simulates ON CONFLICT DO NOTHING
                return
            self.store["processed_events"][key] = params
            self._last_result = [(key,)]
            return

        if "INSERT INTO alerts" in normalized:
            alert_id, corr_key = params[0], params[4]
            if corr_key in self.store["alerts_by_corr"]:
                self._last_result = []                      # Prevents duplicate fused alert
                return
            self.store["alerts_by_corr"][corr_key] = alert_id
            self._last_result = [(alert_id,)]
            return

        if "INSERT INTO alert_evidence" in normalized:
            pair = (params[0], params[1])
            self.store["evidence"].add(pair)
            self._last_result = []
            return

        if "INSERT INTO audit_log" in normalized:
            self.store["audits"].append(params)
            self._last_result = []

    def fetchone(self) -> tuple[Any, ...] | None:
        return self._last_result[0] if self._last_result else None


class _FakeConnection:
    """Minimal psycopg-compatible connection tracking commits."""

    def __init__(self) -> None:
        self.commits = 0
        self.store: dict[str, Any] = {
            "processed_events": {},
            "alerts_by_corr": {},
            "evidence": set(),
            "audits": [],
        }

    def cursor(self) -> _FakeCursor:
        return _FakeCursor(self.store)

    def commit(self) -> None:
        self.commits += 1


def test_consumer_batch_replay_keeps_single_alert_and_audit_row() -> None:
    """Replaying the same Kafka batch twice must not duplicate alerts or audit entries."""
    base_ts = datetime(2026, 12, 26, 18, 0, 0, tzinfo=timezone.utc)
    badge = FusionEventV1(
        site_id="site-a",
        area_id="door-north-01",
        source_id="pacs-a1",
        kind=EventKind.ACCESS_CONTROL,
        source_seq=201,
        event_ts=base_ts,
        payload={"badge_status": "granted"},
    )
    motion = FusionEventV1(
        site_id="site-a",
        area_id="door-north-01",
        source_id="vms-a1",
        kind=EventKind.VIDEO_DETECTION,
        source_seq=901,
        event_ts=base_ts + timedelta(seconds=8),
        payload={"label": "person", "confidence": 0.96},
    )

    payloads = [
        json.dumps(badge.model_dump(mode="json")).encode("utf-8"),
        json.dumps(motion.model_dump(mode="json")).encode("utf-8"),
    ]

    conn = _FakeConnection()
    repo = FusionRepository(conn)  # type: ignore[arg-type]
    worker = FusionConsumerWorker(FusionConsumerConfig(window_seconds=30), repo)

    created_first = worker.process_batch(payloads)
    created_second = worker.process_batch(payloads)

    assert created_first == 1
    assert created_second == 0
    assert len(conn.store["processed_events"]) == 2
    assert len(conn.store["alerts_by_corr"]) == 1
    assert len(conn.store["audits"]) == 1
    assert conn.commits == 2