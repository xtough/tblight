"""
Tourenbuch light — Release Notes Extractor for CHANGELOG.md

Extracts the Keep-a-Changelog section matching a `v*` version tag for GitHub
Release notes, with a deterministic fallback when no matching version heading
exists yet.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys
from typing import Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
HEADING_RE = re.compile(r"^##\s+\[?([^\]\s]+)\]?(?:\s+-\s+.*)?\s*$")
LINK_DEF_RE = re.compile(r"^\[[^\]]+\]:\s+\S+\s*$")


def _extract_section(markdown: str, target_heading: str) -> Optional[str]:
    """Return the trimmed Markdown body under `## [<target_heading>]`, or None."""
    target_norm = target_heading.strip().lstrip("vV").lower()
    lines = markdown.splitlines()
    collecting = False
    collected: list[str] = []

    for line in lines:
        match = HEADING_RE.match(line)
        if match:
            if collecting:
                break
            heading_name = match.group(1).strip()
            heading_norm = heading_name.lstrip("vV").lower() if target_norm != "unreleased" else heading_name.lower()
            if heading_norm == target_norm:
                collecting = True
            continue
        if collecting:
            collected.append(line)

    if not collecting:
        return None

    # Strip trailing link reference definitions and surrounding blank lines
    while collected and (not collected[-1].strip() or LINK_DEF_RE.match(collected[-1].strip())):
        collected.pop()
    while collected and not collected[0].strip():
        collected.pop(0)

    body = "\n".join(collected).strip()
    return body or None


def extract_release_notes(changelog_text: str, tag: str) -> str:
    """Extract release notes for `tag`, falling back to Unreleased or a default summary."""
    clean_tag = tag.strip()
    if clean_tag:
        exact = _extract_section(changelog_text, clean_tag)
        if exact is not None:
            return exact

    unreleased = _extract_section(changelog_text, "Unreleased")
    if unreleased is not None:
        return unreleased

    label = clean_tag or "this release"
    return f"Prebuilt release for {label}. See `CHANGELOG.md` for details."


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="extract_changelog.py",
        description="Extract release notes for a version tag from CHANGELOG.md.",
    )
    parser.add_argument("--tag", required=True, help="Release tag (e.g. v0.1.0)")
    parser.add_argument(
        "--changelog",
        default=str(REPO_ROOT / "CHANGELOG.md"),
        help="Path to CHANGELOG.md",
    )
    parser.add_argument("--output", default=None, help="Optional output file path (defaults to stdout)")
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    changelog_path = Path(args.changelog)
    if not changelog_path.is_file():
        print(f"ERROR: Changelog file not found: {changelog_path}", file=sys.stderr)
        return 1

    notes = extract_release_notes(changelog_path.read_text(encoding="utf-8"), args.tag) + "\n"
    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(notes, encoding="utf-8")
    else:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stdout.write(notes)
    return 0


if __name__ == "__main__":
    sys.exit(main())
