from __future__ import annotations

import json
import pathlib

from scripts.adapter_health import load_adapters, main, summarize_adapter_fleet


def test_summarize_adapter_fleet_statuses() -> None:
    adapters = [
        {"name": "access-control", "reachable": True, "lag_seconds": 2.0, "error_count": 0},
        {"name": "heartbeat", "reachable": True, "lag_seconds": 45.0, "error_count": 0},
        {"name": "video-inference", "reachable": False, "lag_seconds": None, "error_count": 3},
    ]

    summary = summarize_adapter_fleet(adapters, max_lag_seconds=30.0)

    assert summary["overall_status"] == "degraded"
    assert summary["counts"] == {"healthy": 1, "stale": 1, "degraded": 0, "down": 1}


def test_load_adapters_supports_wrapper_json_and_jsonl(tmp_path: pathlib.Path) -> None:
    wrapper = tmp_path / "fleet.json"
    wrapper.write_text(json.dumps({"adapters": [{"name": "a", "reachable": True}]}), encoding="utf-8")
    assert len(load_adapters(wrapper)) == 1

    jsonl = tmp_path / "fleet.jsonl"
    jsonl.write_text('{"name": "a", "reachable": true}\n{"name": "b", "reachable": true}\n', encoding="utf-8")
    assert len(load_adapters(jsonl)) == 2


def test_cli_strict_exit_code_and_missing_file(tmp_path: pathlib.Path, capsys) -> None:
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text(
        json.dumps([{"name": "heartbeat", "reachable": True, "lag_seconds": 90.0, "error_count": 0}]),
        encoding="utf-8",
    )

    rc = main([str(snapshot), "--json", "--strict"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 2
    assert payload["overall_status"] == "stale"

    assert main([str(tmp_path / "missing.json")]) == 1
