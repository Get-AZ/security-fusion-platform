from __future__ import annotations

import argparse
import json
import pathlib
import sys
from typing import Any


def load_replay_records(path: pathlib.Path) -> list[dict[str, Any]]:
    raw = path.read_text(encoding="utf-8").strip()
    if not raw:
        return []
    if raw.startswith("["):
        data = json.loads(raw)
        if not isinstance(data, list):
            raise ValueError("JSON replay file must contain a list of records.")
        return [item for item in data if isinstance(item, dict)]
    records: list[dict[str, Any]] = []
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        item = json.loads(line)
        if isinstance(item, dict):
            records.append(item)
    return records


def summarize_replay_records(records: list[dict[str, Any]]) -> dict[str, Any]:
    seen_offsets: set[int] = set()
    duplicates = 0
    skipped_offsets = 0
    ordered_offsets: list[int] = []
    last_checkpoint: str | None = None

    for rec in records:
        if "checkpoint" in rec and rec["checkpoint"] is not None:
            last_checkpoint = str(rec["checkpoint"])
        if rec.get("status") == "skipped":
            skipped_offsets += 1
        offset = rec.get("offset")
        if isinstance(offset, int) and not isinstance(offset, bool):
            if offset in seen_offsets:
                duplicates += 1
            else:
                seen_offsets.add(offset)
                ordered_offsets.append(offset)

    gaps = 0
    if len(ordered_offsets) > 1:
        sorted_offsets = sorted(seen_offsets)
        for prev, curr in zip(sorted_offsets, sorted_offsets[1:]):
            if curr > prev + 1:
                gaps += curr - prev - 1

    return {
        "total_records": len(records),
        "unique_offsets": len(seen_offsets),
        "duplicates": duplicates,
        "skipped_records": skipped_offsets,
        "offset_gaps": gaps,
        "min_offset": min(seen_offsets) if seen_offsets else None,
        "max_offset": max(seen_offsets) if seen_offsets else None,
        "last_checkpoint": last_checkpoint,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Summarize deterministic replay records.")
    parser.add_argument("input_path", type=pathlib.Path, help="Path to JSON or JSONL replay records.")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")
    args = parser.parse_args(argv)

    if not args.input_path.exists():
        print(f"Replay file not found: {args.input_path}", file=sys.stderr)
        return 1

    records = load_replay_records(args.input_path)
    summary = summarize_replay_records(records)

    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(
            f"records={summary['total_records']} unique_offsets={summary['unique_offsets']} "
            f"duplicates={summary['duplicates']} skipped={summary['skipped_records']} "
            f"gaps={summary['offset_gaps']} checkpoint={summary['last_checkpoint']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
