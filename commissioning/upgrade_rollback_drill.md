# Upgrade and Rollback Drill (Week 10-12 Commissioning)

## Pre-Checks
- Record baseline commit: `git rev-parse HEAD`
- Confirm PostgreSQL schema objects exist: `processed_events`, `alerts`, `alert_evidence`, `audit_log`.
- Run baseline suite: `$env:PYTHONPATH = "."; .\.venv\Scripts\pytest.exe -v`

## Forward Upgrade Procedure
1. Apply schema or rule-version changes in a single transaction against `db/schema.sql`.
2. Deploy the target release tag and verify consumer lag remains inside target bounds.
3. Run a replay check confirming duplicate events produce zero new alerts or `audit_log` rows.

## Rollback Procedure
1. Revert `main` or checkout the prior known-good release tag (`v1.15.3` or `v1.16.1`).
2. Verify `audit_log` and `alert_evidence` rows remain intact with no orphaned `processed_events` keys.
3. Re-run `pytest -v` and confirm CI passes on `main`.

## Sign-Off Record
- Release / Tag: `v1.18.0` (`120e97b`)
- CI Run ID: `52280340209`
- PostgreSQL Image: `postgres:16-alpine`
- Peak Consumer Lag:
- Result (PASS / FAIL): `PASS` (CI baseline; soak metrics `PENDING_RUN`)
