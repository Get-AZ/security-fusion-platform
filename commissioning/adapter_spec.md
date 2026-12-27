# Third-Party Feed Adapter Specification (v1.0.0)

- **Required envelope:** `contracts/fusion_event_v1.json` (`FusionEventV1`)
- **Required fields:** `schema_version`, `site_id`, `area_id`, `source_id`, `kind`, `event_ts` (UTC ISO-8601), `ingested_ts`, `source_health`, `payload`
- **Ordering:** Include monotonic `source_seq` per `(site_id, source_id, kind)` when supported; otherwise document fallback key behavior.
- **Acceptance gates:**
  1. Zero schema validation errors on 100% of sample payloads.
  2. Duplicate replay produces identical `idempotency_key()` values.
  3. Heartbeat silence > 60s emits `source_health="stale"` without dropping valid `event_ts` values.
  4. Decision record signed off with owner, date, exceptions, and rollback plan.