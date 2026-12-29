![Security Fusion Platform - From site telemetry to analyst decisions](assets/security-fusion-cover.webp)


# security-fusion-platform

Deterministic multi-site security fusion platform correlating access-control and staged vision telemetry over Kafka, PostgreSQL, and SQLite WAL edge spooling. Enforces Pydantic v2 and JSON Schema contracts, `FEED_STALE` gap isolation, database-gated idempotent replays, and a persistent analyst queue state machine with HMAC-SHA256 evidence exports.

## Architecture & Core Modules

| Path | Responsibility |
| --- | --- |
| `contracts/fusion_event_v1.py`, `contracts/fusion_event_v1.json` | Pydantic v2 and JSON Schema contracts for normalized fusion events |
| `adapters/vision_adapter.py`, `adapters/access_control_adapter.py`, `adapters/heartbeat_adapter.py` | Telemetry normalization and planned `v1.1.0` PACS/heartbeat adapter stubs |
| `site_buffer/outbox_spool.py` | SQLite WAL edge spooling for WAN disconnect buffering and ordered replay |
| `fusion_engine/consumer.py`, `fusion_engine/repository.py`, `fusion_engine/staleness.py` | Kafka consumption, DB-gated idempotency, and `FEED_STALE` gap detection |
| `fusion_engine/rules/v1_badge_motion.py` | Deterministic badge-and-motion correlation rules |
| `console_api/queue_service.py`, `console_api/export_service.py` | Analyst queue transition enforcement and HMAC-SHA256 signed evidence bundles |
| `db/schema.sql`, `docker-compose.yml` | Relational schema (`processed_events`, `alerts`, `audit_log`) and local Kafka/PostgreSQL stack |
| `scripts/run_two_site_soak.py` | End-to-end two-site soak and replay-idempotency harness |

## Repository Structure

```text
security-fusion-platform/
├── adapters/
│   ├── access_control_adapter.py
│   ├── heartbeat_adapter.py
│   └── vision_adapter.py
├── artifacts/
│   └── soak/
│       ├── consumer_lag.txt
│       ├── consumer_lag_repeat.txt
│       ├── soak_repeat_run.log
│       └── soak_run.log
├── commissioning/
│   ├── acceptance_matrix.md
│   ├── adapter_spec.md
│   └── sizing_model.py
├── console_api/
│   ├── export_service.py
│   └── queue_service.py
├── contracts/
│   ├── fusion_event_v1.json
│   └── fusion_event_v1.py
├── db/
│   └── schema.sql
├── docs/
│   ├── operator_runbook.md
│   └── postmortem_site_b_wan_outage.md
├── fusion_engine/
│   ├── rules/
│   │   └── v1_badge_motion.py
│   ├── consumer.py
│   ├── repository.py
│   └── staleness.py
├── scripts/
│   └── run_two_site_soak.py
├── site_buffer/
│   └── outbox_spool.py
├── tests/
│   ├── console/
│   │   └── test_queue_and_export.py
│   ├── eval/
│   │   └── test_fusion_metrics.py
│   ├── outages/
│   │   └── test_wan_spool_replay.py
│   └── replay/
│       ├── test_milestone1_parity.py
│       └── test_repository_idempotency.py
├── docker-compose.yml
├── pyproject.toml
├── README.md
└── requirements.lock.txt
```

_Local-only directories (`.venv/', `.pytest_cache/', `__pycache__/`) are excluded via `.gitignore`._

## Verification & Release (`v1.0.0`)

* **Release tag:** [`v1.0.0`](https://github.com/Get-AZ/security-fusion-platform/releases/tag/v1.0.0) on `main` (commissioning commit `e7a3d6c`, hygiene commit `3015524`).
* **Test baseline:** `8/8` `pytest` tests passing (`0.34s`-`0.36s`) across contracts, replay idempotency, SQLite WAL spooling, queue transitions, and HMAC-SHA256 export verification.
* **Live soak proof:** `artifacts/soak/soak_run.log`, `artifacts/soak/soak_repeat_run.log`, `artifacts/soak/consumer_lag.txt`, and `artifacts/soak/consumer_lag_repeat.txt` (`LAG = 0` at offset `40`, `newly_created=0`; PostgreSQL steady at `processed_events=6`, `alerts=3`, `audit_log=3`).

| Stage | Result | Evidence |
| --- | --- | --- |
| Repeat soak & replay | PASS | 7 new messages consumed; `newly_created=0`; DB counts unchanged (`artifacts/soak/soak_repeat_run.log`) |
| Consumer lag check | PASS | `CURRENT-OFFSET 40`, `LOG-END-OFFSET 40`, `LAG 0` on `fusion.events.v1:0` (`artifacts/soak/consumer_lag_repeat.txt`) |
| Fusion stack teardown | PASS | `fusion-kafka`, `fusion-postgres`, and `security-fusion-platform_default` removed |
| Peer DB restoration | PASS | `community-ops-pg` restored (`0.0.0.0:5432->5432/tcp`) |

## Quick Start

### 1. Run Local Test Suite

```powershell
Set-Location "$env:USERPROFILE\Desktop\security-fusion-platform"
$env:PYTHONPATH = "."
.\.venv\Scripts\pytest.exe -v
```

### 2. Run Two-Site Soak & Replay Verification

Follow [Operator Runbook](https://github.com/Get-AZ/security-fusion-platform/blob/v1.0.0/docs/operator_runbook.md) to bring up Kafka and PostgreSQL, execute `scripts/run_two_site_soak.py`, confirm `newly_created=0` and `LAG = 0`, tear down the fusion containers, and verify `community-ops-pg` remains healthy on port `5432`.

## Operational & Commissioning Docs

* [Acceptance Matrix](https://github.com/Get-AZ/security-fusion-platform/blob/v1.0.0/commissioning/acceptance_matrix.md) - Commissioning sign-off gates and pass/fail criteria
* [Operator Runbook](https://github.com/Get-AZ/security-fusion-platform/blob/v1.0.0/docs/operator_runbook.md) - Startup, soak execution, teardown, and port `5432` recovery procedures
* [Site B WAN Outage Postmortem](https://github.com/Get-AZ/security-fusion-platform/blob/v1.0.0/docs/postmortem_site_b_wan_outage.md) - Outage timeline, WAL spooling behavior, and replay guarantees
* [Adapter Spec](https://github.com/Get-AZ/security-fusion-platform/blob/v1.0.0/commissioning/adapter_spec.md) & [Sizing Model](https://github.com/Get-AZ/security-fusion-platform/blob/v1.0.0/commissioning/sizing_model.py) - Ingestion contracts and capacity scaling helpers
