#!/usr/bin/env python3
"""Export the Tourenbuch light FastAPI OpenAPI 3.1 schema without a server or DB."""

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / "frontend" / "src" / "api" / "openapi.generated.json"


def export_openapi(output_path: Path) -> Path:
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    import app as backend

    schema = backend.app.openapi()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(schema, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return output_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Export the FastAPI OpenAPI 3.1 specification as JSON without "
            "starting a server or opening TB6.sqlite."
        )
    )
    parser.add_argument(
        "output",
        nargs="?",
        default=str(DEFAULT_OUTPUT),
        help=f"Destination JSON file (default: {DEFAULT_OUTPUT.relative_to(REPO_ROOT)})",
    )
    args = parser.parse_args(argv)
    out = export_openapi(Path(args.output))
    print(f"Wrote OpenAPI schema to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
