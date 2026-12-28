import json
from pathlib import Path

import pytest

from scripts import coverage_badge


@pytest.mark.parametrize(
    ("percent", "expected"),
    [
        (95.0, "brightgreen"),
        (90.0, "brightgreen"),
        (89.9, "green"),
        (80.0, "green"),
        (75.0, "yellowgreen"),
        (65.0, "yellow"),
        (55.0, "orange"),
        (49.9, "red"),
        (0.0, "red"),
    ],
)
def test_badge_color_thresholds(percent: float, expected: str) -> None:
    assert coverage_badge.badge_color(percent) == expected


def test_build_badge_zero_total() -> None:
    badge = coverage_badge.build_badge(0, 0)
    assert badge == {
        "schemaVersion": 1,
        "label": "coverage",
        "message": "0.0%",
        "color": "red",
    }


def test_cli_generates_badge_and_summary(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    be_json = tmp_path / "backend.json"
    fe_json = tmp_path / "frontend.json"
    badge_out = tmp_path / "badges" / "coverage.json"
    summary_out = tmp_path / "summary.md"

    be_json.write_text(
        json.dumps({"totals": {"covered_lines": 800, "num_statements": 1000}}),
        encoding="utf-8",
    )
    fe_json.write_text(
        json.dumps({"total": {"lines": {"covered": 900, "total": 1000}}}),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        "sys.argv",
        [
            "coverage_badge.py",
            "--backend-json",
            str(be_json),
            "--frontend-json",
            str(fe_json),
            "--badge-out",
            str(badge_out),
            "--summary-out",
            str(summary_out),
        ],
    )
    assert coverage_badge.main() == 0

    badge = json.loads(badge_out.read_text(encoding="utf-8"))
    assert badge == {
        "schemaVersion": 1,
        "label": "coverage",
        "message": "85.0%",
        "color": "green",
    }

    summary = summary_out.read_text(encoding="utf-8")
    assert "| Backend (`pytest`) | 800 | 1000 | 80.0% |" in summary
    assert "| Frontend (`vitest`) | 900 | 1000 | 90.0% |" in summary
    assert "| **Combined** | **1700** | **2000** | **85.0%** |" in summary
