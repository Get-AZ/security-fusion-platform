from __future__ import annotations

import json
from collections import deque
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from confluent_kafka import Consumer, KafkaError

from contracts.fusion_event_v1 import FusionEventV1
from fusion_engine.repository import FusionRepository
from fusion_engine.rules.v1_badge_motion import BadgeMotionRuleV1


@dataclass(frozen=True)
class FusionConsumerConfig:
    """Runtime settings for the Kafka-backed fusion consumer."""

    bootstrap_servers: str = "localhost:9092"
    group_id: str = "fusion-engine-v1"
    topic: str = "fusion.events.v1"
    window_seconds: int = 30
    max_window_events: int = 5000                         # Bounds memory during bursts/replays


class FusionConsumerWorker:
    """Consumes normalized events, evaluates rules, and gates Kafka commits on DB writes."""

    def __init__(
        self,
        config: FusionConsumerConfig,
        repo: FusionRepository,
        rule: BadgeMotionRuleV1 | None = None,
    ) -> None:
        self.config = config
        self.repo = repo
        self.rule = rule or BadgeMotionRuleV1(window_seconds=config.window_seconds)
        self._window: deque[FusionEventV1] = deque(maxlen=config.max_window_events)
        self._stale_sources: set[str] = set()

    def set_stale_sources(self, stale_sources: set[str]) -> None:
        """Update active stale feed identifiers reported by the heartbeat monitor."""
        self._stale_sources = set(stale_sources)

    def process_batch(self, raw_payloads: list[bytes]) -> int:
        """Validate, persist, correlate, and commit a batch; returns alerts newly created."""
        events: list[FusionEventV1] = []
        for raw in raw_payloads:
            data = json.loads(raw.decode("utf-8"))            # Decode UTF-8 JSON Kafka value
            event = FusionEventV1.model_validate(data)      # Enforce v1 schema & UTC timestamps
            self.repo.record_event(event)                   # Idempotent insert into processed_events
            events.append(event)
            self._window.append(event)

        # Prune events outside the correlation window relative to the latest observed event_ts.
        if events:
            latest_ts = max(e.event_ts for e in events)
            cutoff = latest_ts - (self.rule.window * 2)
            retained = [e for e in self._window if e.event_ts >= cutoff]
            self._window.clear()
            self._window.extend(retained)

        drafts = self.rule.evaluate(list(self._window), stale_sources=self._stale_sources)
        created_count = 0
        for draft in drafts:
            if self.repo.upsert_fused_alert(draft):
                created_count += 1

        self.repo.conn.commit()                             # Commit DB state before Kafka offset commit
        return created_count

    def run(self, poll_timeout_s: float = 1.0, batch_size: int = 100) -> None:
        """Poll Kafka continuously until KeyboardInterrupt."""
        consumer = Consumer(
            {
                "bootstrap.servers": self.config.bootstrap_servers,
                "group.id": self.config.group_id,
                "auto.offset.reset": "earliest",
                "enable.auto.commit": False,                # Manual commit prevents lost writes on crash
            }
        )
        consumer.subscribe([self.config.topic])
        buffer: list[Any] = []

        try:
            while True:
                msg = consumer.poll(timeout=poll_timeout_s)
                if msg is None:
                    if buffer:
                        self._flush(consumer, buffer)
                        buffer.clear()
                    continue
                if msg.error():
                    if msg.error().code() == KafkaError._PARTITION_EOF:
                        continue
                    raise RuntimeError(f"Kafka consumer error: {msg.error()}")

                buffer.append(msg)
                if len(buffer) >= batch_size:
                    self._flush(consumer, buffer)
                    buffer.clear()
        except KeyboardInterrupt:
            if buffer:
                self._flush(consumer, buffer)
        finally:
            consumer.close()                                # Leave group cleanly & flush final offsets

    def _flush(self, consumer: Consumer, messages: list[Any]) -> None:
        """Commit a polled batch to PostgreSQL first, then store/commit Kafka offsets."""
        payloads = [m.value() for m in messages if m.value() is not None]
        if payloads:
            self.process_batch(payloads)
        consumer.commit(asynchronous=False)                 # Synchronous commit matches DB durability