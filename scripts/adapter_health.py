from __future__ import annotations

import argparse
import json
import pathlib
import sys
from typing import Any


def evaluate_adapter_health(
    adapter: dict[str, Any],
    max_lag_seconds: float = 30.0,
) -> dict[str, Any]:
    name = str(adapter.get("name", "unknown"))
    reachable = bool(adapter.get("reachable", False))
    error_count = int(adapter.get("error_count", 0) or 0)
    lag_raw = adapter.get("lag_seconds")
    lag_seconds = float(lag_raw) if lag_raw is not None else None

    if not reachable:
        status = "down"
        reason = "unreachable"
    elif error_count > 0:
        status = "degraded"
        reason = f"errors={error_count}"
    elif lag_seconds is not None and lag_seconds > max_lag_seconds:
        status = "stale"
        reason = f"lag={lag_seconds}s>{max_lag_seconds}s"
    else:
        status = "healthy"
        reason = "ok"

    return {
        "name": name,
        "status": status,
        "reason": reason,
        "lag_seconds": lag_seconds,
        "error_count": error_count,
    }


def summarize_adapter_fleet(
    adapters: list[dict[str, Any]],
    max_lag_seconds: float = 30.0,
) -> dict[str, Any]:
    results = [evaluate_adapter_health(item, max_lag_seconds=max_lag_seconds) for item in adapters]
    counts = {"healthy": 0, "stale": 0, "degraded": 0, "down": 0}
    for item in results:
        counts[item["status"]] = counts.get(item["status"], 0) + 1

    overall = "healthy"
    if counts["down"] > 0 or counts["degraded"] > 0:
        overall = "degraded"
    elif counts["stale"] > 0:
        overall = "stale"

    return {
        "overall_status": overall,
        "total_adapters": len(results),
        "counts": counts,
        "adapters": results,
    }


def load_adapters(path: pathlib.Path) -> list[dict[str, Any]]:
    raw = path.read_text(encoding="utf-8").strip()
    if not raw:
        return []
    if raw.startswith("["):
        data = json.loads(raw)
        if not isinstance(data, list):
            raise ValueError("JSON adapter file must contain a list.")
        return [item for item in data if isinstance(item, dict)]
    if raw.startswith("{"):
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            data = None
        if isinstance(data, dict) and isinstance(data.get("adapters"), list):
            return [item for item in data["adapters"] if isinstance(item, dict)]
    records: list[dict[str, Any]] = []
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        item = json.loads(line)
        if isinstance(item, dict):
            records.append(item)
    return records


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Summarize adapter health snapshots.")
    parser.add_argument("input_path", type=pathlib.Path, help="Path to JSON or JSONL adapter status.")
    parser.add_argument("--max-lag-seconds", type=float, default=30.0, help="Lag threshold before stale.")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit non-zero if overall_status is not healthy.",
    )
    args = parser.parse_args(argv)

    if not args.input_path.exists():
        print(f"Adapter snapshot not found: {args.input_path}", file=sys.stderr)
        return 1

    adapters = load_adapters(args.input_path)
    summary = summarize_adapter_fleet(adapters, max_lag_seconds=args.max_lag_seconds)

    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        c = summary["counts"]
        print(
            f"overall={summary['overall_status']} total={summary['total_adapters']} "
            f"healthy={c['healthy']} stale={c['stale']} degraded={c['degraded']} down={c['down']}"
        )

    if args.strict and summary["overall_status"] != "healthy":
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
