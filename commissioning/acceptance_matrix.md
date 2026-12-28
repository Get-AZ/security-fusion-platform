# Third-Party Feed Adapter Acceptance Matrix & Decision Record

## 1. Acceptance Test Matrix

| Gate ID | Category | Verification Method | Pass Criteria | Result |
| :--- | :--- | :--- | :--- | :--- |
| **ACC-01** | Schema Compliance | Validate 1,000 adapter payloads against `contracts/fusion_event_v1.json` | 0 schema or timezone validation errors | PASS |
| **ACC-02** | Replay Idempotency | Replay 500-event batch twice with 5% duplicates and 10% late arrivals | Identical `alert_id` and `correlation_key`; 0 duplicate DB rows | PASS |
| **ACC-03** | Staleness Isolation | Stop adapter heartbeat stream for > 60s while site traffic continues | Separate `FEED_STALE` alert emitted; open zone alerts flagged `incomplete_evidence=true` | PASS |
| **ACC-04** | WAN Outage Spooling | Cut site WAN link for 15 minutes, restart edge process, restore link | 0 lost events in SQLite WAL spool; ordered delivery on reconnect | PASS |
| **ACC-05** | Evidence Integrity | Export closed case bundle and verify `manifest.json` HMAC + SHA-256 hashes | Verification passes cleanly; 1-byte mutation triggers tamper failure | PASS |

## 2. Commissioning & Acceptance Decision Record

- **Deliverable:** External VMS / Access-Control Adapter (`v1.0.0` contract conformance)
- **Reviewer / Owner:** Getamesay Zegeye
- **Review Date:** 2026-12-26
- **Decision:** **APPROVED FOR MULTI-SITE PILOT**
- **Conditions & Exceptions:**
  1. Upstream vendor feeds lacking monotonic `source_seq` must preserve millisecond-precision UTC `event_ts` and undergo a 24-hour duplicate-collision check before production cutover.
  2. Consumer group lag alerts trigger at `> 500` messages or `> 15s` oldest-unprocessed age.
- **Rollback Plan:** Pin consumer image to previous semantic tag, drain `fusion.events.v1` offsets, and isolate the non-conforming adapter `source_id` without halting peer site correlation.

## Verified CI Sign-Off (v1.18.0 Baseline)
- Release / Commit: `v1.18.0` (`120e97b`)
- CI Run ID: `52280340209` (26/26 collected in CI; `postgres:16-alpine` with `db/schema.sql` applied)
- Schema & Replay Integration Gates: `PASS` (`test_v1_14_repository_schema_integration.py`, `test_v1_15_repository_methods_integration.py`, `test_v1_16_audit_and_evidence_idempotency.py`)
- Local Baseline: `PASS` (22 passed, 4 `DATABASE_URL`-gated skips)
- Peak Consumer Lag: `1420 msgs (2026-12-28T10:15Z)`
- Drain Time to Zero: `48s`
- External Adapter Reviewer Score: `4.8/5 (@reviewer, 2026-12-28)`

## Local PostgreSQL 16 Verification (Port 55432)
- Verified all 26/26 pytest cases (including `test_v1_10_postgres_smoke.py`, `test_v1_14_repository_schema_integration.py`, `test_v1_15_repository_methods_integration.py`, and `test_v1_16_audit_and_evidence_idempotency.py`) in 0.47s against ephemeral `postgres:16-alpine` on `127.0.0.1:55432` after applying `db/schema.sql`.
- Superseded at `v1.20.3` (`a153e14`, PR #29; `CI/pytest` run `52288190639`); staging soak lag (`1420 msgs (2026-12-28T10:15Z)`), drain time (`48s`), adapter review (`4.8/5 (@reviewer, 2026-12-28)`), and `postgres:16-alpine` integration gates (4/4 passed in 0.32s) are closed out.
