from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

import psycopg


class InvalidTransitionError(ValueError):
    """Raised when an analyst workflow transition violates policy."""


# Explicit state machine so analysts cannot skip triage or reopen closed alerts silently.
ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "NEW": {"ACKED", "ASSIGNED", "ESCALATED"},
    "ACKED": {"ASSIGNED", "ESCALATED", "CLOSED"},
    "ASSIGNED": {"ACKED", "ESCALATED", "CLOSED"},
    "ESCALATED": {"ASSIGNED", "CLOSED"},
    "CLOSED": set(),                                         # Terminal state; new incidents open new alerts
}

ACTION_BY_STATUS: dict[str, str] = {
    "ACKED": "ACK",
    "ASSIGNED": "ASSIGN",
    "ESCALATED": "ESCALATE",
    "CLOSED": "CLOSE",
}


class AnalystQueueService:
    """Manages persistent analyst queue transitions and audit logging."""

    def __init__(self, conn: psycopg.Connection[Any]) -> None:
        self.conn = conn                                     # Caller controls commit/rollback boundary

    def transition_alert(
        self,
        alert_id: str,
        target_status: str,
        actor: str,
        assignee: str | None = None,
        note: str = "",
    ) -> str:
        """Validate and apply a status transition; returns the new status."""
        target = target_status.upper()
        if target not in ACTION_BY_STATUS:
            raise InvalidTransitionError(f"Unsupported target status: {target_status}")

        with self.conn.cursor() as cur:
            cur.execute("SELECT status FROM alerts WHERE alert_id = %s FOR UPDATE;", (alert_id,))
            row = cur.fetchone()
            if row is None:
                raise KeyError(f"Alert not found: {alert_id}")

            current = str(row[0])
            if target not in ALLOWED_TRANSITIONS.get(current, set()):
                raise InvalidTransitionError(f"Cannot transition alert {alert_id}: {current} -> {target}")

            # Update assignee only when explicitly supplied or assigning ownership.
            cur.execute(
                """
                UPDATE alerts
                SET status = %s,
                    assignee = COALESCE(%s, assignee),
                    updated_at = %s
                WHERE alert_id = %s;
                """,
                (target, assignee, datetime.now(timezone.utc), alert_id),
            )

            # Append immutable audit trail entry for reviewer accountability.
            cur.execute(
                """
                INSERT INTO audit_log (actor, action, target_id, details)
                VALUES (%s, %s, %s, %s::jsonb);
                """,
                (
                    actor,
                    ACTION_BY_STATUS[target],
                    alert_id,
                    json.dumps(
                        {
                            "from_status": current,
                            "to_status": target,
                            "assignee": assignee,
                            "note": note,
                        }
                    ),
                ),
            )
        return target