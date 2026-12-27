from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from console_api.export_service import EvidenceExportService
from console_api.queue_service import AnalystQueueService, InvalidTransitionError


class _QueueCursor:
    """In-memory cursor for testing AnalystQueueService transitions."""

    def __init__(self, alerts: dict[str, list[Any]], audits: list[tuple[Any, ...]]) -> None:
        self.alerts = alerts
        self.audits = audits
        self._result: list[tuple[Any, ...]] = []

    def __enter__(self) -> "_QueueCursor":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        return None

    def execute(self, sql: str, params: tuple[Any, ...] | None = None) -> None:
        params = params or ()
        normalized = " ".join(sql.split())
        if "SELECT status FROM alerts" in normalized:
            row = self.alerts.get(params[0])
            self._result = [(row[0],)] if row else []
        elif "UPDATE alerts" in normalized:
            status, assignee, updated_at, alert_id = params
            row = self.alerts[alert_id]
            row[0] = status
            if assignee is not None:
                row[1] = assignee
            row[2] = updated_at
        elif "INSERT INTO audit_log" in normalized:
            self.audits.append(params)

    def fetchone(self) -> tuple[Any, ...] | None:
        return self._result[0] if self._result else None


class _QueueConn:
    """Minimal connection wrapper for queue unit tests."""

    def __init__(self, initial_status: str = "NEW") -> None:
        self.alerts = {"ALT-001": [initial_status, None, None]}
        self.audits: list[tuple[Any, ...]] = []

    def cursor(self) -> _QueueCursor:
        return _QueueCursor(self.alerts, self.audits)


def test_queue_enforces_valid_transitions_and_blocks_skipping_to_closed() -> None:
    """NEW -> CLOSED must fail; NEW -> ACKED -> ESCALATED -> CLOSED must succeed."""
    conn = _QueueConn("NEW")
    service = AnalystQueueService(conn)  # type: ignore[arg-type]

    with pytest.raises(InvalidTransitionError):
        service.transition_alert("ALT-001", "CLOSED", actor="analyst-1")

    assert service.transition_alert("ALT-001", "ACKED", actor="analyst-1") == "ACKED"
    assert service.transition_alert("ALT-001", "ESCALATED", actor="analyst-1", assignee="lead-1") == "ESCALATED"
    assert service.transition_alert("ALT-001", "CLOSED", actor="lead-1", note="Verified authorized badge") == "CLOSED"
    assert len(conn.audits) == 3


def test_export_bundle_verifies_and_detects_tampering(tmp_path: Path) -> None:
    """Modifying an exported artifact after signing must fail integrity verification."""
    exporter = EvidenceExportService(signing_key=b"dev-secret-key-change-in-prod")
    bundle = exporter.write_bundle(
        output_dir=tmp_path / "case-ALT-001",
        alert_record={"alert_id": "ALT-001", "status": "CLOSED"},
        events=[{"idempotency_key": "ev-1", "kind": "access_control"}],
        clip_refs=[{"camera_id": "cam-a1", "clip_ref": "s3://clips/alt-001.mp4"}],
        rule_snapshot={"rule_id": "badge_plus_motion", "version": "1.0.0"},
        audit_entries=[{"actor": "lead-1", "action": "CLOSE"}],
        exported_by="analyst-1",
    )

    ok, errors = exporter.verify_bundle(bundle)
    assert ok is True
    assert errors == []

    # Simulate tampering with evidence after export.
    alert_file = bundle / "alert.json"
    alert_file.write_text('{"alert_id": "ALT-001", "status": "NEW"}', encoding="utf-8")

    ok_after, errors_after = exporter.verify_bundle(bundle)
    assert ok_after is False
    assert any("hash mismatch in alert.json" in e for e in errors_after)