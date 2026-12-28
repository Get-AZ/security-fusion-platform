"""Replay idempotency and malformed payload checks for v1.6.0 worker wiring."""

from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest
from pydantic import ValidationError

from adapters.access_control_adapter import normalize_pacs_event
from adapters.heartbeat_adapter import build_heartbeat_fusion_event
from fusion_engine.consumer import FusionConsumerConfig, FusionConsumerWorker
from fusion_engine.repository import FusionRepository


def _build_worker_with_cursor(fetchone_side_effect) -> tuple[FusionConsumerWorker, MagicMock]:
    mock_cursor = MagicMock()
    mock_cursor.fetchone.side_effect = fetchone_side_effect
    mock_conn = MagicMock()
    mock_conn.cursor.return_value.__enter__.return_value = mock_cursor

    repo = FusionRepository(mock_conn)
    worker = FusionConsumerWorker(
        config=FusionConsumerConfig(window_seconds=60),
        repo=repo,
    )
    worker.set_stale_sources({"site-a:vms-a1"})
    return worker, mock_cursor


def test_worker_duplicate_batch_replay_creates_zero_new_alerts() -> None:
    ts = datetime(2026, 12, 28, 8, 0, 0, tzinfo=timezone.utc)
    raw = {
        "site_id": "site-a",
        "area_id": "lobby",
        "source_id": "pacs-a1",
        "source_seq": 10,
        "event_ts": ts,
        "badge_status": "GRANTED",
        "credential_id": "cred-42",
    }

    pacs_event = normalize_pacs_event(raw)
    hb_event = build_heartbeat_fusion_event(
        "site-a",
        "hb-a1",
        area_id="lobby",
        source_seq=11,
        event_ts=ts,
    )
    batch = [
        pacs_event.model_dump_json().encode("utf-8"),
        hb_event.model_dump_json().encode("utf-8"),
    ]

    worker, _ = _build_worker_with_cursor([None, None])
    first_created = worker.process_batch(batch)
    assert isinstance(first_created, int)

    worker_replay, _ = _build_worker_with_cursor([
        (pacs_event.idempotency_key(),),
        (hb_event.idempotency_key(),),
    ])
    replay_created = worker_replay.process_batch(batch)
    assert replay_created == 0


def test_worker_rejects_malformed_json_and_schema_mismatch() -> None:
    worker, mock_cursor = _build_worker_with_cursor([])

    with pytest.raises(Exception):
        worker.process_batch([b"{not-valid-json"])

    with pytest.raises(ValidationError):
        worker.process_batch([b'{"schema_version":"bad"}'])

    assert not mock_cursor.execute.called
