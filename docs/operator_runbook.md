# Operator Runbook — Security Fusion Platform

## 1. Growing Kafka Consumer Lag (`fusion-engine-v1`)
1. **Check group lag:**
   `docker exec fusion-kafka /opt/kafka/bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 --describe --group fusion-engine-v1`
2. **Diagnose bottleneck:**
   - If PostgreSQL lock contention is high, inspect active transactions in `alerts` and `processed_events`.
   - If a burst replay is underway, verify `max_window_events` memory usage and allow batch commits (`batch_size=100`) to drain.
3. **Safe rollback:** Stop the consumer worker (`SIGINT` so `finally: consumer.close()` flushes committed offsets), deploy the prior tagged build, and restart. PostgreSQL `ON CONFLICT` constraints guarantee replay safety.

## 2. Stale Feed / Heartbeat Silence (`FEED_STALE`)
1. Confirm whether the outage is isolated to one sensor (`source_id`) or an entire site (`site_id`).
2. Check local outbox spool health on the affected site (`SqliteOutboxSpool.stats()`): verify `pending_count` is growing and `total_attempts` reflects WAN retry backoff rather than schema errors.
3. Advise analysts that any alert carrying `incomplete_evidence=true` must be held in `ACKED` or `ESCALATED` until the missing feed reconnects and replays.

## 3. Evidence Export & Integrity Verification
1. Generate bundle via `EvidenceExportService.write_bundle(...)` and confirm `EXPORT_CASE` is recorded in `audit_log`.
2. Before external handoff, run `EvidenceExportService.verify_bundle(bundle_dir)` to validate the HMAC-SHA256 signature and every artifact SHA-256 digest.