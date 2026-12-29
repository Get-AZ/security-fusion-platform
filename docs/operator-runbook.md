# Operator Runbook - Security Fusion Platform

Baseline: `main` at `e2bd75a` (`v1.20.7`), local suite `36 passed, 4 skipped`.

## Release Baseline

| Tag | Scope | Key Artifacts |
| --- | --- | --- |
| `v1.20.4` | Commissioning Baseline Reconciliation | `postgres:16-alpine` soak and integration gates |
| `v1.20.5` | Commissioning Doc Lint & CI Coverage | `scripts/lint_commissioning_docs.py`, CI wiring, `tests/test_lint_commissioning_docs.py` |
| `v1.20.6` | Replay Diagnostics CLI | `scripts/replay_diagnostics.py`, `tests/test_replay_diagnostics.py` |
| `v1.20.7` | Adapter Health CLI & JSONL Loader Fix | `scripts/adapter_health.py`, multi-object JSONL fallback, `tests/test_adapter_health.py` |

## Pre-PR & Local Verification Gates

Run from the repository root with `.venv` active:

- `python scripts\lint_commissioning_docs.py`
- `python -m pytest -q`

## Diagnostic Commands

- Replay diagnostics: `python scripts\replay_diagnostics.py data\replay.jsonl --json`
- Adapter health check: `python scripts\adapter_health.py data\fleet.json --max-lag-seconds 30 --json --strict`

## Database & Environment Hygiene

- Keep integration test containers isolated on `postgres:16-alpine` (port `55432`) and clear temporary `DATABASE_URL` overrides after verification runs.
- Enforce commissioning doc lint rules (`PENDING_RUN`, `REPLACE_WITH`, `REAL_`, and required metric labels) before merging release slices.
- Merge PRs with `--delete-branch`, fast-forward `main`, prune stale refs (`git fetch --prune --tags origin`), and confirm the post-merge `main` CI run before tagging.
