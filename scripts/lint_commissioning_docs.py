from __future__ import annotations

import pathlib
import sys

TARGETS = (
    pathlib.Path("commissioning/acceptance_matrix.md"),
    pathlib.Path("commissioning/soak_lag_summary.md"),
)
FORBIDDEN_TOKENS = ("PENDING_RUN", "REPLACE_WITH", "REAL_")
REQUIRED_LABELS = (
    "Peak Consumer Lag",
    "Drain Time to Zero",
    "External Adapter Reviewer Score",
)


def main() -> int:
    errors: list[str] = []
    combined_text: list[str] = []

    for path in TARGETS:
        if not path.exists():
            errors.append(f"Missing required commissioning doc: {path}")
            continue
        content = path.read_text(encoding="utf-8")
        combined_text.append(content)
        for token in FORBIDDEN_TOKENS:
            if token in content:
                errors.append(f"{path}: forbidden placeholder token {token}")

    joined = "\n".join(combined_text)
    for label in REQUIRED_LABELS:
        if label not in joined:
            errors.append(f"Missing required metric label: {label}")

    if errors:
        for err in errors:
            print(err, file=sys.stderr)
        return 1

    print("Commissioning doc lint passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
