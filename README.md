Set-Location "$env:USERPROFILE\Desktop\security-fusion-platform"
$utf8NoBom = New-Object System.Text.UTF8Encoding $false

$readme = @'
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
