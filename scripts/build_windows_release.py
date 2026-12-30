"""
Tourenbuch light — Backward-Compatible Windows Release Assembler Wrapper

Delegates to `scripts/build_release.py` with `--target win64`. Kept for
compatibility with existing local workflows and scripts.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Optional

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from build_release import (  # noqa: E402, F401
    APP_PYTHON_FILES,
    FORBIDDEN_ARCHIVE_PATTERNS,
    PYTHON_EMBED_MINOR,
    PYTHON_EMBED_SHA256,
    PYTHON_EMBED_URL,
    PYTHON_EMBED_VERSION,
    REPO_ROOT,
    SCHEMA_FILES,
    TARGET_SPECS,
    build_release,
    compute_sha256,
    configure_windows_pth_file as configure_pth_file,
    create_deterministic_zip,
    download_verified_file as download_embed_zip,
    normalize_version_tag,
    smoke_test_release,
    verify_sha256,
    write_sha256_file,
)


def build_windows_release(
    *,
    version: str,
    output_dir: Path,
    repo_root: Path = REPO_ROOT,
    frontend_dist: Optional[Path] = None,
    requirements_path: Optional[Path] = None,
    embed_zip: Optional[Path] = None,
    embed_url: str = PYTHON_EMBED_URL,
    embed_sha256: str = PYTHON_EMBED_SHA256,
    python_minor: str = PYTHON_EMBED_MINOR,
    skip_pip: bool = False,
) -> tuple[Path, Path]:
    """Assemble `tblight-<version>-win64.zip` and its `.sha256` file via `build_release`."""
    _ = python_minor  # pinned via TARGET_SPECS["win64"]
    return build_release(
        target="win64",
        version=version,
        output_dir=output_dir,
        repo_root=repo_root,
        frontend_dist=frontend_dist,
        requirements_path=requirements_path,
        runtime_archive=embed_zip,
        runtime_url=embed_url,
        runtime_sha256=embed_sha256,
        skip_pip=skip_pip,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="build_windows_release.py",
        description="Assemble and optionally smoke-test a Windows 11 embeddable release ZIP.",
    )
    parser.add_argument("--version", default="v0.0.0-dev", help="Release version tag (e.g. v1.2.0)")
    parser.add_argument(
        "--output-dir",
        default=str(REPO_ROOT / "release_build"),
        help="Output directory for the assembled ZIP and SHA-256 file",
    )
    parser.add_argument(
        "--frontend-dist",
        default=str(REPO_ROOT / "frontend" / "dist"),
        help="Path to prebuilt frontend/dist directory",
    )
    parser.add_argument(
        "--requirements",
        default=str(REPO_ROOT / "requirements.txt"),
        help="Path to pinned requirements.txt",
    )
    parser.add_argument(
        "--embed-zip",
        default=None,
        help="Use a local Python embeddable ZIP instead of downloading from python.org",
    )
    parser.add_argument(
        "--embed-sha256",
        default=PYTHON_EMBED_SHA256,
        help="Expected SHA-256 digest of the Python embeddable ZIP",
    )
    parser.add_argument(
        "--smoke-test",
        action="store_true",
        help="Run the end-to-end Windows smoke test on the built ZIP after assembly",
    )
    parser.add_argument(
        "--smoke-test-zip",
        default=None,
        help="Run only the end-to-end Windows smoke test against an existing release ZIP",
    )
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.smoke_test_zip:
        smoke_test_release(Path(args.smoke_test_zip))
        print(f"Smoke test PASSED: {args.smoke_test_zip}")
        return 0

    zip_path, sha_path = build_windows_release(
        version=args.version,
        output_dir=Path(args.output_dir),
        repo_root=REPO_ROOT,
        frontend_dist=Path(args.frontend_dist),
        requirements_path=Path(args.requirements),
        embed_zip=Path(args.embed_zip) if args.embed_zip else None,
        embed_sha256=args.embed_sha256,
    )
    print(f"Built release archive: {zip_path}")
    print(f"Wrote SHA-256 file:    {sha_path}")

    if args.smoke_test:
        smoke_test_release(zip_path)
        print(f"Smoke test PASSED: {zip_path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
