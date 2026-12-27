-- Tracks every ingested event so duplicate Kafka deliveries are ignored on replay.
CREATE TABLE IF NOT EXISTS processed_events (
    idempotency_key       TEXT PRIMARY KEY,
    site_id               TEXT NOT NULL,
    source_id             TEXT NOT NULL,
    kind                  TEXT NOT NULL,
    source_seq            BIGINT,
    event_ts              TIMESTAMPTZ NOT NULL,
    ingested_ts           TIMESTAMPTZ NOT NULL,
    source_health         TEXT NOT NULL,
    raw_payload           JSONB NOT NULL,
    first_seen_at         TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Stores versioned correlation and staleness rules for reproducible audits.
CREATE TABLE IF NOT EXISTS rule_versions (
    rule_id               TEXT NOT NULL,
    version               TEXT NOT NULL,
    window_seconds        INTEGER NOT NULL,
    description           TEXT NOT NULL,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (rule_id, version)
);

-- Persistent analyst queue for fused alerts and feed-health alerts.
CREATE TABLE IF NOT EXISTS alerts (
    alert_id              TEXT PRIMARY KEY,
    alert_type            TEXT NOT NULL,
    site_id               TEXT NOT NULL,
    area_id               TEXT NOT NULL,
    correlation_key       TEXT NOT NULL UNIQUE,
    rule_id               TEXT NOT NULL,
    rule_version          TEXT NOT NULL,
    status                TEXT NOT NULL DEFAULT 'NEW',
    assignee              TEXT,
    incomplete_evidence   BOOLEAN NOT NULL DEFAULT FALSE,
    reason_summary        TEXT NOT NULL,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Links each alert to its contributing source events and optional clip references.
CREATE TABLE IF NOT EXISTS alert_evidence (
    alert_id              TEXT NOT NULL REFERENCES alerts(alert_id) ON DELETE CASCADE,
    event_idempotency_key TEXT NOT NULL REFERENCES processed_events(idempotency_key),
    clip_ref              TEXT,
    PRIMARY KEY (alert_id, event_idempotency_key)
);

-- Append-only audit log for analyst transitions and evidence exports.
CREATE TABLE IF NOT EXISTS audit_log (
    audit_id              BIGSERIAL PRIMARY KEY,
    actor                 TEXT NOT NULL,
    action                TEXT NOT NULL,
    target_id             TEXT NOT NULL,
    details               JSONB NOT NULL DEFAULT '{}'::jsonb,
    occurred_at           TIMESTAMPTZ NOT NULL DEFAULT NOW()
);