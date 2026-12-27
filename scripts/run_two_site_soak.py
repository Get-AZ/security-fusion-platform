from __future__ import annotations

import json
import os
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import psycopg
from confluent_kafka import Consumer, Producer, TopicPartition

from contracts.fusion_event_v1 import EventKind, FusionEventV1
from fusion_engine.consumer import FusionConsumerConfig, FusionConsumerWorker
from fusion_engine.repository import FusionRepository
from site_buffer.outbox_spool import SqliteOutboxSpool

PG_DSN = os.getenv("FUSION_PG_DSN", "postgresql://fusion:fusion_dev_password@localhost:5432/fusion_db")
BOOTSTRAP = os.getenv("FUSION_KAFKA_BOOTSTRAP", "localhost:9092")
TOPIC = "fusion.events.v1"


def publish_events(producer: Producer, events: list[FusionEventV1]) -> None:
    """Publish validated FusionEventV1 records keyed by site_id and flush broker acks."""
    for event in events:
        producer.produce(
            topic=TOPIC,
            key=event.site_id.encode("utf-8"),
            value=json.dumps(event.model_dump(mode="json")).encode("utf-8"),
        )
    producer.flush(timeout=10.0)


def build_site_pair(site_id: str, area_id: str, seq_base: int, ts: datetime) -> list[FusionEventV1]:
    """Create a correlated access-control + video-detection pair for one simulated site."""
    return [
        FusionEventV1(
            site_id=site_id,
            area_id=area_id,
            source_id=f"pacs-{site_id}",
            kind=EventKind.ACCESS_CONTROL,
            source_seq=seq_base,
            event_ts=ts,
            payload={"badge_status": "granted", "badge_id": f"B-{seq_base}"},
        ),
        FusionEventV1(
            site_id=site_id,
            area_id=area_id,
            source_id=f"vms-{site_id}",
            kind=EventKind.VIDEO_DETECTION,
            source_seq=seq_base + 1,
            event_ts=ts + timedelta(seconds=6),
            payload={"label": "person", "confidence": 0.95},
        ),
    ]


def run_soak_drill() -> None:
    """Execute a 3-phase two-site soak, WAN disconnect spool, and duplicate replay check."""
    base_ts = datetime.now(timezone.utc)
    producer = Producer({"bootstrap.servers": BOOTSTRAP})

    # Phase 1: Normal two-site delivery to Kafka.
    site_a_events = build_site_pair("site-a", "door-north-01", 1000, base_ts)
    site_b_online = build_site_pair("site-b", "gate-east-02", 2000, base_ts + timedelta(seconds=2))
    publish_events(producer, site_a_events + site_b_online)

    # Phase 2: Simulated site-b WAN disconnect -> buffer in local SQLite WAL spool.
    with tempfile.TemporaryDirectory() as tmp_dir:
        spool = SqliteOutboxSpool(Path(tmp_dir) / "site_b_wan.db")
        site_b_offline = build_site_pair("site-b", "gate-east-02", 2100, base_ts + timedelta(seconds=45))
        for ev in site_b_offline:
            spool.enqueue(ev)
        print("During WAN outage spool stats:", spool.stats())

        # Phase 3: Reconnect -> drain spool to Kafka, then replay site-a events for idempotency.
        spool.flush(lambda batch: publish_events(producer, batch))
        print("After reconnect spool stats:", spool.stats())
        spool.close()

    publish_events(producer, site_a_events)

    with psycopg.connect(PG_DSN) as conn:
        repo = FusionRepository(conn)
        worker = FusionConsumerWorker(
            FusionConsumerConfig(bootstrap_servers=BOOTSTRAP, group_id="soak-verifier-v1", topic=TOPIC),
            repo,
        )
        consumer = Consumer(
            {
                "bootstrap.servers": BOOTSTRAP,
                "group.id": "soak-verifier-v1",
                "auto.offset.reset": "earliest",
                "enable.auto.commit": False,
            }
        )
        assigned: list[TopicPartition] = []

        def on_assign(_consumer: Consumer, partitions: list[TopicPartition]) -> None:
            assigned.clear()
            assigned.extend(partitions)

        consumer.subscribe([TOPIC], on_assign=on_assign)

        # Wait up to 10s for initial partition assignment before counting idle polls.
        deadline = time.monotonic() + 10.0
        while not assigned and time.monotonic() < deadline:
            consumer.poll(timeout=0.5)

        raw_batch: list[bytes] = []
        last_offsets: dict[tuple[str, int], int] = {}
        empty_polls = 0
        while empty_polls < 4:
            msg = consumer.poll(timeout=1.0)
            if msg is None:
                empty_polls += 1
                continue
            if not msg.error() and msg.value() is not None:
                empty_polls = 0
                raw_batch.append(msg.value())
                last_offsets[(msg.topic(), msg.partition())] = msg.offset() + 1

        created = worker.process_batch(raw_batch) if raw_batch else 0
        if last_offsets:
            tps = [TopicPartition(topic, part, offset) for (topic, part), offset in last_offsets.items()]
            consumer.commit(offsets=tps, asynchronous=False)
        consumer.close()

        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM processed_events;")
            ev_count = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM alerts;")
            alert_count = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM audit_log;")
            audit_count = cur.fetchone()[0]

    print(f"Assigned partitions={len(assigned)}, Consumed messages={len(raw_batch)} (committed partitions={len(last_offsets)})")
    print(f"Postgres counts -> processed_events={ev_count}, alerts={alert_count}, audit_log={audit_count}, newly_created={created}")


if __name__ == "__main__":
    run_soak_drill()