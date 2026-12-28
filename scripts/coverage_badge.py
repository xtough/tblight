"""Compute combined backend + frontend line coverage badge JSON and Markdown summary."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def badge_color(percent: float) -> str:
    if percent >= 90.0:
        return "brightgreen"
    if percent >= 80.0:
        return "green"
    if percent >= 70.0:
        return "yellowgreen"
    if percent >= 60.0:
        return "yellow"
    if percent >= 50.0:
        return "orange"
    return "red"


def load_backend_totals(path: Path) -> tuple[int, int]:
    data = json.loads(path.read_text(encoding="utf-8"))
    totals = data["totals"]
    return int(totals["covered_lines"]), int(totals["num_statements"])


def load_frontend_totals(path: Path) -> tuple[int, int]:
    data = json.loads(path.read_text(encoding="utf-8"))
    lines = data["total"]["lines"]
    return int(lines["covered"]), int(lines["total"])


def pct(covered: int, total: int) -> float:
    return (covered / total * 100.0) if total > 0 else 0.0


def build_badge(covered: int, total: int) -> dict[str, object]:
    percent = round(pct(covered, total), 1)
    return {
        "schemaVersion": 1,
        "label": "coverage",
        "message": f"{percent:.1f}%",
        "color": badge_color(percent),
    }


def build_summary_markdown(
    be_covered: int,
    be_total: int,
    fe_covered: int,
    fe_total: int,
) -> str:
    total_covered = be_covered + fe_covered
    total_lines = be_total + fe_total
    return "\n".join(
        [
            "### Code Coverage",
            "",
            "| Suite | Covered Lines | Total Lines | Line Coverage |",
            "| --- | ---: | ---: | ---: |",
            f"| Backend (`pytest`) | {be_covered} | {be_total} | {pct(be_covered, be_total):.1f}% |",
            f"| Frontend (`vitest`) | {fe_covered} | {fe_total} | {pct(fe_covered, fe_total):.1f}% |",
            f"| **Combined** | **{total_covered}** | **{total_lines}** | **{pct(total_covered, total_lines):.1f}%** |",
            "",
        ]
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend-json", type=Path, required=True)
    parser.add_argument("--frontend-json", type=Path, required=True)
    parser.add_argument("--badge-out", type=Path, required=True)
    parser.add_argument("--summary-out", type=Path)
    args = parser.parse_args()

    be_covered, be_total = load_backend_totals(args.backend_json)
    fe_covered, fe_total = load_frontend_totals(args.frontend_json)

    badge = build_badge(be_covered + fe_covered, be_total + fe_total)
    args.badge_out.parent.mkdir(parents=True, exist_ok=True)
    args.badge_out.write_text(json.dumps(badge, indent=2) + "\n", encoding="utf-8")

    summary = build_summary_markdown(be_covered, be_total, fe_covered, fe_total)
    if args.summary_out is not None:
        args.summary_out.parent.mkdir(parents=True, exist_ok=True)
        with args.summary_out.open("a", encoding="utf-8") as fh:
            fh.write(summary)
    else:
        print(summary, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
