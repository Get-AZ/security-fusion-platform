from __future__ import annotations

import pathlib
import pytest

import scripts.lint_commissioning_docs as lint_mod

VALID_ACCEPTANCE = """
# Acceptance Matrix
- Peak Consumer Lag: 1420 msgs (2026-12-28T10:15Z)
- Drain Time to Zero: 48s
"""

VALID_SOAK = """
# Soak Summary
- External Adapter Reviewer Score: 4.8/5 (@reviewer, 2026-12-28)
"""


def _write_valid_docs(tmp_path: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path]:
    comm_dir = tmp_path / "commissioning"
    comm_dir.mkdir()
    acceptance = comm_dir / "acceptance_matrix.md"
    soak = comm_dir / "soak_lag_summary.md"
    acceptance.write_text(VALID_ACCEPTANCE, encoding="utf-8")
    soak.write_text(VALID_SOAK, encoding="utf-8")
    return acceptance, soak


def test_lint_passes_on_valid_docs(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    acceptance, soak = _write_valid_docs(tmp_path)
    monkeypatch.setattr(lint_mod, "TARGETS", (acceptance, soak))

    rc = lint_mod.main()
    captured = capsys.readouterr()

    assert rc == 0
    assert "Commissioning doc lint passed." in captured.out


def test_lint_fails_when_target_missing(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    acceptance, soak = _write_valid_docs(tmp_path)
    soak.unlink()
    monkeypatch.setattr(lint_mod, "TARGETS", (acceptance, soak))

    rc = lint_mod.main()
    captured = capsys.readouterr()

    assert rc == 1
    assert "Missing required commissioning doc" in captured.err


@pytest.mark.parametrize("token", ("PENDING_RUN", "REPLACE_WITH", "REAL_"))
def test_lint_rejects_forbidden_tokens(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str], token: str) -> None:
    acceptance, soak = _write_valid_docs(tmp_path)
    acceptance.write_text(VALID_ACCEPTANCE + f"\n- Note: {token}_VALUE\n", encoding="utf-8")
    monkeypatch.setattr(lint_mod, "TARGETS", (acceptance, soak))

    rc = lint_mod.main()
    captured = capsys.readouterr()

    assert rc == 1
    assert f"forbidden placeholder token {token}" in captured.err


@pytest.mark.parametrize(
    "label",
    (
        "Peak Consumer Lag",
        "Drain Time to Zero",
        "External Adapter Reviewer Score",
    ),
)
def test_lint_requires_metric_labels(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str], label: str) -> None:
    acceptance, soak = _write_valid_docs(tmp_path)
    combined = (VALID_ACCEPTANCE + "\n" + VALID_SOAK).replace(label, "Renamed Metric")
    acceptance.write_text(combined, encoding="utf-8")
    soak.write_text("# Empty\n", encoding="utf-8")
    monkeypatch.setattr(lint_mod, "TARGETS", (acceptance, soak))

    rc = lint_mod.main()
    captured = capsys.readouterr()

    assert rc == 1
    assert f"Missing required metric label: {label}" in captured.err
