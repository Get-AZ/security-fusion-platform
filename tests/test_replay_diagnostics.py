from __future__ import annotations

import json
import pathlib

from scripts.replay_diagnostics import load_replay_records, main, summarize_replay_records


def test_summarize_replay_records_detects_duplicates_gaps_and_checkpoint() -> None:
    records = [
        {"offset": 10, "status": "ok", "checkpoint": "cp-1"},
        {"offset": 11, "status": "skipped", "checkpoint": "cp-2"},
        {"offset": 11, "status": "ok", "checkpoint": "cp-2"},
        {"offset": 14, "status": "ok", "checkpoint": "cp-3"},
    ]

    summary = summarize_replay_records(records)

    assert summary == {
        "total_records": 4,
        "unique_offsets": 3,
        "duplicates": 1,
        "skipped_records": 1,
        "offset_gaps": 2,
        "min_offset": 10,
        "max_offset": 14,
        "last_checkpoint": "cp-3",
    }


def test_load_replay_records_supports_jsonl_and_json_array(tmp_path: pathlib.Path) -> None:
    jsonl_path = tmp_path / "replay.jsonl"
    jsonl_path.write_text('{"offset": 1}\n{"offset": 2}\n', encoding="utf-8")
    assert len(load_replay_records(jsonl_path)) == 2

    json_path = tmp_path / "replay.json"
    json_path.write_text(json.dumps([{"offset": 5}, {"offset": 6}]), encoding="utf-8")
    assert len(load_replay_records(json_path)) == 2


def test_cli_json_and_missing_file(tmp_path: pathlib.Path, capsys) -> None:
    sample = tmp_path / "sample.jsonl"
    sample.write_text('{"offset": 1, "checkpoint": "cp-a"}\n', encoding="utf-8")

    rc = main([str(sample), "--json"])
    out = capsys.readouterr().out
    assert rc == 0
    assert json.loads(out)["last_checkpoint"] == "cp-a"

    missing_rc = main([str(tmp_path / "missing.jsonl")])
    assert missing_rc == 1
