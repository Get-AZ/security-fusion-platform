## [v1.20.0] - 2026-12-28
- Recorded 26/26 local PostgreSQL 16 verification (postgres:16-alpine, port 55432) in commissioning/acceptance_matrix.md; CI run `52283588878` passed.
## [v1.18.2] - 2026-12-28
- Recorded verified CI run `52281292945` sign-off in `commissioning/acceptance_matrix.md`, `commissioning/upgrade_rollback_drill.md`, and `commissioning/soak_lag_summary.md`.

## [v1.18.0] - 2026-12-28
- Added `commissioning/soak_lag_summary.md` for consumer-lag soak and recovery verification.

## [v1.17.1] - 2026-12-28
- Synced `CHANGELOG.md` through `v1.16.1` and added `commissioning/upgrade_rollback_drill.md`.

## [v1.16.1] - 2026-12-28
- Fixed `ValueError` in `tests/replay/test_v1_16_audit_and_evidence_idempotency.py` by computing `event_ts` via `timedelta`.

## [v1.16.0] - 2026-12-28 (superseded)
- Added `tests/replay/test_v1_16_audit_and_evidence_idempotency.py` covering `alert_evidence` conflict handling and `audit_log` immutability.

## [v1.15.3] - 2026-12-28
- Fixed `FusedAlertDraft` import (`fusion_engine.rules.v1_badge_motion`) and `FusionEventV1` fields in `tests/replay/test_v1_15_repository_methods_integration.py`.

## [v1.15.0] - [v1.15.2] - 2026-12-28 (superseded)
- Initial `FusionRepository` integration test branch and import-path iterations.

## [v1.14.1] - 2026-12-28
- Aligned `processed_events` columns in `tests/replay/test_v1_14_repository_schema_integration.py`.

## [v1.14.0] - 2026-12-28 (superseded)
- Added schema-backed PostgreSQL repository integration test.

## [v1.13.0] - 2026-12-28
- Applied `db/schema.sql` in CI and added `_flush` synchronous commit tests.

# Changelog

All notable releases of `security-fusion-platform` through `v1.12.0` (CI run `52271222293` passing on `ubuntu-latest` with `postgres:16-alpine` and `DATABASE_URL`).

Note: `requirements.lock.txt` is intentionally excluded from Linux CI installs because direct runtime installation (`confluent-kafka`, `psycopg[binary]`, `pydantic`, `pytest`) is required for green `ubuntu-latest` runs.

| Version | PR | Commit | Deliverable | Status |
| --- | --- | --- | --- | --- |
| `v1.1.0` | PR #1 | `f9b4f48` | PACS/heartbeat adapters, staleness helpers, replay dedup | Released |
| `v1.2.0` | PR #2 | `abed340` | Adapter normalization and `FEED_STALE` integration test | Released |
| `v1.3.0` | PR #3 | `22dab58` | `FusionEventV1` helpers (`normalize_pacs_event`, `build_heartbeat_fusion_event`) | Tagged (superseded by `v1.3.1`) |
| `v1.3.1` | PR #4 | `107a6b7` | `schema_version` default `1.0.0` and `stale_sources=set()` test fix | Released |
| `v1.4.0` | PR #5 | `2b0f73d` | `FusionEventV1` rule evaluation with stale sources | Released |
| `v1.5.0` | PR #6 | `6240928` | `FusionConsumerWorker` UTF-8 JSON byte batch test + stale sources | Released |
| `v1.6.0` | PR #7 | `45ecd61` | Worker replay idempotency and malformed-payload guard tests | Released |
| `v1.7.0` | PR #8 | `830a5d9` | GitHub Actions `pytest` CI workflow (`.github/workflows/ci.yml`) | Released (run `52265598618` failed) |
| `v1.7.1` | PR #9 | `48f5826` | CI runtime deps (`confluent-kafka`, `psycopg[binary]`) | Released (run `52266658733` passed) |
| `v1.8.0` | PR #10 | `ad6f3c6` | Lockfile CI fallback + `CHANGELOG.md` | Released (run `52267475551` failed) |
| `v1.8.1` | PR #11 | `b9da4f8` | Direct runtime dependency install on `ubuntu-latest` | Released (run `52267898843` passed) |
| `v1.8.2` | PR #12 | `5759711` | Sync `CHANGELOG.md` through `v1.8.1` + Linux CI lockfile note | Released (run `52268691728` passed) |
| `v1.9.0` | PR #13 | `c974568` | `postgres:16-alpine` service container and `DATABASE_URL` in CI | Released (run `52269451375` passed) |
| `v1.10.0` | PR #14 | `4a53d11` | `DATABASE_URL`-gated PostgreSQL idempotency smoke test | Released (run `52270371635` passed) |
| `v1.11.0` | PR #15 | `6f86752` | `FusionConsumerWorker.run()` lifecycle test stub (skipped) | Released (run `52271222293` passed) |
| `v1.12.0` | PR #16 | pending | Monkeypatched `run()` lifecycle tests + `CHANGELOG.md` sync | Pending |
