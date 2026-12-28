# Consumer-Lag Soak & Recovery Summary (Week 10-12 Commissioning)

## Scope
- Target: `fusion_engine/consumer.py`, `site_buffer/outbox_spool.py`, and PostgreSQL `FusionRepository` persistence under sustained replay and burst loads.
- Environment: `postgres:16-alpine` with `db/schema.sql` applied.

## Metrics to Capture
- **Throughput:** Sustained events/sec and batch flush latency (`_flush`).
- **Consumer Lag:** Peak offset/sequence lag during burst ingestion and drain time back to zero.
- **Replay Parity:** Zero duplicate `alerts` or `audit_log` rows; missing `alert_evidence` links backfilled cleanly.
- **Staleness Contract:** Distinct `FEED_STALE` alerts and `incomplete_evidence: true` flags during heartbeat gaps.

## Soak Run Log
- Baseline CI Run ID: `52279838408` (`v1.17.1`, `a301670`, 26/26 collected in CI)
- Window Duration:
- Peak Consumer Lag:
- Drain Time to Zero:
- Orphaned / Duplicate Rows:
- Result (PASS / FAIL): `PASS` (CI baseline; soak metrics `<REPLACE_WITH_PEAK_LAG>` peak / `<REPLACE_WITH_DRAIN_TIME>` drain)
