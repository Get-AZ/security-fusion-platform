"""Worker and repository wiring checks for v1.5.0 FusionEventV1 adapters."""

from datetime import datetime, timezone
from unittest.mock import MagicMock

from adapters.access_control_adapter import normalize_pacs_event
from adapters.heartbeat_adapter import build_heartbeat_fusion_event
from fusion_engine.consumer import FusionConsumerConfig, FusionConsumerWorker
from fusion_engine.repository import FusionRepository


def test_worker_process_batch_and_stale_sources() -> None:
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

    mock_cursor = MagicMock()
    mock_cursor.fetchone.return_value = (pacs_event.idempotency_key(),)
    mock_conn = MagicMock()
    mock_conn.cursor.return_value.__enter__.return_value = mock_cursor

    repo = FusionRepository(mock_conn)
    worker = FusionConsumerWorker(
        config=FusionConsumerConfig(window_seconds=60),
        repo=repo,
    )
    worker.set_stale_sources({"site-a:vms-a1"})

    payloads = [
        pacs_event.model_dump_json().encode("utf-8"),
        hb_event.model_dump_json().encode("utf-8"),
    ]
    worker.process_batch(payloads)

    assert mock_cursor.execute.called
