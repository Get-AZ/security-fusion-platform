# Blameless Postmortem — Drill-01: Site-B WAN Partition & Replay Burst

- **Date:** 2026-12-26
- **Severity:** SEV-3 (Simulated Site-B WAN Partition, 15-minute duration)
- **Summary:** During a simulated WAN disconnect at `site-b`, live telemetry delivery to Kafka paused while local access-control and video events continued generating. The edge `SqliteOutboxSpool` buffered all events without loss, `FEED_STALE` alerted operators within 60s, and reconnect replay restored full alert parity with zero duplicates.

## Timeline (UTC)
- **19:00:00** — Baseline two-site traffic healthy (`site-a` and `site-b` at 30 EPS combined).
- **19:02:00** — Simulated WAN drop injected on `site-b`; `outbox_spool` transitioned to local buffering (`PENDING` queue growing).
- **19:03:01** — Silence detector emitted `HLT-...` (`FEED_STALE`) for `site-b:vms-b1`; zone alerts marked `incomplete_evidence=true`.
- **19:17:00** — WAN restored; `SqliteOutboxSpool.flush()` drained queued batches in `(event_ts, source_seq)` order, followed by a duplicate replay injection.
- **19:17:04** — Consumer committed all replayed events; `processed_events` and `alerts` counts matched expected unique totals with 0 duplicate alerts.

## What Went Well & Action Items
- **Went well:** SQLite WAL + `FULL` sync survived an intentional edge worker restart mid-outage; idempotency keys absorbed duplicate reconnect deliveries cleanly.
- **Action items:**
  1. Surface `oldest_pending_age_seconds` directly on the analyst queue header alongside `incomplete_evidence`.
  2. Add an automated CI smoke check running `scripts/run_two_site_soak.py` against ephemeral containers on release tags.