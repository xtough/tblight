"""Unit tests for Windows embeddable release assembly, changelog extraction, and release workflow."""

from __future__ import annotations

import hashlib
from pathlib import Path
import sys
import zipfile

import pytest

REPO_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import build_windows_release as bwr
import extract_changelog as ec


def _make_fake_embed_zip(path: Path) -> str:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("python.exe", b"MZ-fake-psf-signed")
        zf.writestr("python312.dll", b"MZ-fake-dll")
        zf.writestr("python312.zip", b"PK-fake-stdlib")
        zf.writestr("python312._pth", "python312.zip\n.\n#import site\n")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _make_fake_frontend_dist(dist_dir: Path) -> Path:
    (dist_dir / "assets").mkdir(parents=True)
    (dist_dir / "index.html").write_text("<!doctype html><html><body>Tourenbuch light</body></html>", encoding="utf-8")
    (dist_dir / "assets" / "index-abc.js").write_text("console.log('tb');", encoding="utf-8")
    return dist_dir


# ── Task 3.1: Windows Release Assembler ──────────────────────────────────────


def test_build_windows_release_layout_pth_isolation_and_sha256(tmp_path: Path):
    fake_embed = tmp_path / "python-3.12.10-embed-amd64.zip"
    embed_sha = _make_fake_embed_zip(fake_embed)
    fake_dist = _make_fake_frontend_dist(tmp_path / "dist")
    out_dir = tmp_path / "out"

    zip_path, sha_path = bwr.build_windows_release(
        version="0.1.0",
        output_dir=out_dir,
        repo_root=REPO_ROOT,
        frontend_dist=fake_dist,
        embed_zip=fake_embed,
        embed_sha256=embed_sha,
        skip_pip=True,
    )

    assert zip_path == out_dir / "tblight-v0.1.0-win64.zip"
    assert sha_path == out_dir / "tblight-v0.1.0-win64.zip.sha256"
    assert zip_path.is_file()
    assert sha_path.is_file()

    # Verify .sha256 file matches actual archive digest
    sha_line = sha_path.read_text(encoding="utf-8").strip()
    digest_hex, filename = sha_line.split()
    assert filename == zip_path.name
    assert digest_hex == bwr.compute_sha256(zip_path)

    # Verify archive structure and invariants
    with zipfile.ZipFile(zip_path, "r") as zf:
        names = set(zf.namelist())
        prefix = "tblight-v0.1.0-win64/"

        assert f"{prefix}tblight.cmd" in names
        assert f"{prefix}LICENSE" in names
        assert f"{prefix}runtime/python.exe" in names
        assert f"{prefix}runtime/python312._pth" in names
        assert f"{prefix}app/tblight.py" in names
        assert f"{prefix}app/app.py" in names
        assert f"{prefix}app/migrate_to_sqlite.py" in names
        assert f"{prefix}app/fdb_restore.py" in names
        assert f"{prefix}app/validate_migration_fidelity.py" in names
        assert f"{prefix}app/schema/schema.sql" in names
        assert f"{prefix}app/schema/seed_reference.sql" in names
        assert f"{prefix}app/frontend/dist/index.html" in names
        assert f"{prefix}app/frontend/dist/assets/index-abc.js" in names

        # No pre-created TB6.sqlite, no Node.js runtime, no tests or __pycache__
        for member in names:
            low = member.lower()
            assert not low.endswith("tb6.sqlite"), f"Unexpected DB in archive: {member}"
            assert "node.exe" not in low, f"Unexpected Node binary in archive: {member}"
            assert "__pycache__" not in low, f"Unexpected cache in archive: {member}"
            assert "/test_" not in low, f"Unexpected test file in archive: {member}"

        # Verify ._pth isolation lines
        pth_lines = zf.read(f"{prefix}runtime/python312._pth").decode("utf-8").splitlines()
        assert pth_lines == [
            "python312.zip",
            ".",
            r"Lib\site-packages",
            r"..\app",
            "import site",
        ]


def test_build_windows_release_rejects_sha256_mismatch(tmp_path: Path):
    fake_embed = tmp_path / "python-3.12.10-embed-amd64.zip"
    _make_fake_embed_zip(fake_embed)
    fake_dist = _make_fake_frontend_dist(tmp_path / "dist")

    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        bwr.build_windows_release(
            version="v0.1.0",
            output_dir=tmp_path / "out",
            repo_root=REPO_ROOT,
            frontend_dist=fake_dist,
            embed_zip=fake_embed,
            embed_sha256="0" * 64,
            skip_pip=True,
        )


def test_build_windows_release_rejects_missing_frontend_dist(tmp_path: Path):
    fake_embed = tmp_path / "python-3.12.10-embed-amd64.zip"
    embed_sha = _make_fake_embed_zip(fake_embed)

    with pytest.raises(FileNotFoundError, match="Prebuilt frontend not found"):
        bwr.build_windows_release(
            version="v0.1.0",
            output_dir=tmp_path / "out",
            repo_root=REPO_ROOT,
            frontend_dist=tmp_path / "missing-dist",
            embed_zip=fake_embed,
            embed_sha256=embed_sha,
            skip_pip=True,
        )


def test_create_deterministic_zip_blocks_forbidden_files(tmp_path: Path):
    stage = tmp_path / "stage"
    stage.mkdir()
    (stage / "TB6.sqlite").write_bytes(b"SQLite format 3\x00")
    with pytest.raises(RuntimeError, match="Forbidden file"):
        bwr.create_deterministic_zip(stage, tmp_path / "bad.zip", root_prefix="tblight-v0.1.0-win64")


# ── Task 3.2: Changelog Release Notes Extractor ──────────────────────────────


SAMPLE_CHANGELOG = """# Changelog

## [Unreleased]

### Added
- Upcoming feature work.

## [0.2.0] - 2026-12-29

### Added
- Windows 11 prebuilt release package.

### Fixed
- Port conflict message.

## [0.1.0] - 2026-12-01

### Added
- Initial MVP.

[Unreleased]: https://github.com/xtough/tblight/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/xtough/tblight/compare/v0.1.0...v0.2.0
"""


def test_extract_changelog_matches_version_with_or_without_v_prefix():
    notes = ec.extract_release_notes(SAMPLE_CHANGELOG, "v0.2.0")
    assert "Windows 11 prebuilt release package." in notes
    assert "Port conflict message." in notes
    assert "Initial MVP." not in notes
    assert "Upcoming feature work." not in notes
    assert "[0.2.0]:" not in notes

    notes_plain = ec.extract_release_notes(SAMPLE_CHANGELOG, "0.1.0")
    assert notes_plain == "### Added\n- Initial MVP."


def test_extract_changelog_falls_back_to_unreleased_then_default():
    fallback_unreleased = ec.extract_release_notes(SAMPLE_CHANGELOG, "v9.9.9")
    assert "Upcoming feature work." in fallback_unreleased

    empty_changelog = "# Changelog\n\n## [Unreleased]\n\n"
    fallback_default = ec.extract_release_notes(empty_changelog, "v0.3.0")
    assert "v0.3.0" in fallback_default
    assert "CHANGELOG.md" in fallback_default


def test_extract_changelog_cli_writes_output_file(tmp_path: Path):
    cl = tmp_path / "CHANGELOG.md"
    cl.write_text(SAMPLE_CHANGELOG, encoding="utf-8")
    out = tmp_path / "notes.md"

    assert ec.main(["--tag", "v0.2.0", "--changelog", str(cl), "--output", str(out)]) == 0
    assert "Windows 11 prebuilt release package." in out.read_text(encoding="utf-8")


# ── Task 4.1: GitHub Actions Release Workflow Contract ───────────────────────


def test_release_workflow_triggers_gates_and_permissions():
    wf_path = REPO_ROOT / ".github" / "workflows" / "release.yml"
    assert wf_path.is_file()
    text = wf_path.read_text(encoding="utf-8")

    # Strict v* tag trigger (never matches catalog-* tags) + manual workflow_dispatch dry run
    assert '- "v*"' in text
    assert "workflow_dispatch:" in text

    # Job dependency chain: test -> frontend -> package-windows -> release
    assert "needs: test" in text
    assert "needs: [test, frontend]" in text
    assert "runs-on: windows-latest" in text
    assert "scripts/build_windows_release.py" in text
    assert "--smoke-test" in text
    assert "needs: package-windows" in text
    assert "if: startsWith(github.ref, 'refs/tags/v')" in text
    assert "contents: write" in text
    assert "scripts/extract_changelog.py" in text
    assert "gh release create" in text

    # Verify release_build/ is gitignored
    gitignore = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "release_build/" in gitignore
