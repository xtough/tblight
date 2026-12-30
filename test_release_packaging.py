"""Unit tests for Windows embeddable release assembly, changelog extraction, and release workflow."""

from __future__ import annotations

import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import threading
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


# ── Task 1.1: Native POSIX & Windows Launcher Contracts ────────────────────────


def test_posix_launcher_script_contract_and_lf_endings():
    launcher = REPO_ROOT / "packaging" / "posix" / "tblight"
    assert launcher.is_file()
    raw = launcher.read_bytes()
    assert b"\r\n" not in raw, "POSIX launcher must use LF line endings"
    text = raw.decode("utf-8")
    assert text.startswith("#!/usr/bin/env sh\n")
    assert 'export TB_LAUNCHER_DIR="$SCRIPT_DIR"' in text
    assert "export TB_PACKAGED=1" in text
    assert 'exec "$SCRIPT_DIR/runtime/bin/python3" -I "$SCRIPT_DIR/app/tblight.py" "$@"' in text


@pytest.mark.skipif(sys.platform.startswith("win"), reason="POSIX sh launcher test runs on Linux/macOS")
def test_posix_launcher_native_symlink_and_isolated_execution(tmp_path: Path):
    launcher_src = REPO_ROOT / "packaging" / "posix" / "tblight"
    syntax = subprocess.run(["sh", "-n", str(launcher_src)], capture_output=True, text=True, check=False)
    assert syntax.returncode == 0, f"POSIX syntax error: {syntax.stderr}"

    pkg_dir = tmp_path / "dir with spaces" / "tblight-pkg"
    (pkg_dir / "runtime" / "bin").mkdir(parents=True)
    (pkg_dir / "app").mkdir(parents=True)

    launcher_dst = pkg_dir / "tblight"
    shutil.copy2(launcher_src, launcher_dst)
    launcher_dst.chmod(0o755)
    os.symlink(sys.executable, pkg_dir / "runtime" / "bin" / "python3")

    (pkg_dir / "app" / "tblight.py").write_text(
        "import json, os, sys\n"
        "print(json.dumps({\n"
        "  'launcher_dir': os.environ.get('TB_LAUNCHER_DIR'),\n"
        "  'packaged': os.environ.get('TB_PACKAGED'),\n"
        "  'isolated': sys.flags.isolated,\n"
        "  'args': sys.argv[1:],\n"
        "  'sys_path': sys.path,\n"
        "}))\n",
        encoding="utf-8",
    )

    hostile = tmp_path / "hostile_pp"
    hostile.mkdir()
    (hostile / "fastapi.py").write_text("raise RuntimeError('hostile leaked')\n", encoding="utf-8")

    bin_dir = tmp_path / "user bin"
    bin_dir.mkdir()
    symlink_entry = bin_dir / "tblight"
    os.symlink(launcher_dst, symlink_entry)

    env = dict(os.environ)
    env["PYTHONPATH"] = str(hostile)
    res = subprocess.run(
        [str(symlink_entry), "serve", "--port", "8123"],
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert res.returncode == 0, f"Launcher failed: stdout={res.stdout}\nstderr={res.stderr}"
    import json

    payload = json.loads(res.stdout.strip())
    assert Path(payload["launcher_dir"]).resolve() == pkg_dir.resolve()
    assert payload["packaged"] == "1"
    assert payload["isolated"] == 1
    assert payload["args"] == ["serve", "--port", "8123"]
    assert str(hostile) not in payload["sys_path"]


@pytest.mark.skipif(not sys.platform.startswith("win"), reason="Windows cmd launcher test runs on Windows")
def test_windows_launcher_native_cmd_execution(tmp_path: Path):
    launcher_src = REPO_ROOT / "packaging" / "windows" / "tblight.cmd"
    pkg_dir = tmp_path / "tblight pkg"
    (pkg_dir / "runtime").mkdir(parents=True)
    (pkg_dir / "app").mkdir(parents=True)

    launcher_dst = pkg_dir / "tblight.cmd"
    shutil.copy2(launcher_src, launcher_dst)

    # Create a tiny runtime/python.exe stub via a shim? Windows cmd invokes runtime\python.exe directly.
    # Copy the host venv python.exe? A venv python.exe relies on pyvenv.cfg; use sys.executable via a small
    # symlink/copy only if runnable, or copy python.exe + pyvenv.cfg to verify real cmd.exe forwarding!
    py_exe = Path(sys.executable)
    shutil.copy2(py_exe, pkg_dir / "runtime" / "python.exe")
    venv_cfg = py_exe.parent.parent / "pyvenv.cfg"
    if venv_cfg.is_file():
        shutil.copy2(venv_cfg, pkg_dir / "pyvenv.cfg")
    else:
        for dll in py_exe.parent.glob("python*.dll"):
            shutil.copy2(dll, pkg_dir / "runtime" / dll.name)

    (pkg_dir / "app" / "tblight.py").write_text(
        "import json, os, sys\n"
        "print(json.dumps({\n"
        "  'launcher_dir': os.environ.get('TB_LAUNCHER_DIR'),\n"
        "  'packaged': os.environ.get('TB_PACKAGED'),\n"
        "  'args': sys.argv[1:],\n"
        "}))\n",
        encoding="utf-8",
    )

    env = dict(os.environ)
    if not venv_cfg.is_file():
        env["PYTHONHOME"] = sys.base_prefix

    res = subprocess.run(
        ["cmd", "/c", str(launcher_dst), "serve", "--port", "8123"],
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert res.returncode == 0, f"tblight.cmd failed: stdout={res.stdout}\nstderr={res.stderr}"
    import json

    payload = json.loads(res.stdout.strip())
    assert Path(payload["launcher_dir"]).resolve() == pkg_dir.resolve()
    assert payload["packaged"] == "1"
    assert payload["args"] == ["serve", "--port", "8123"]


# ── Task 1.2: Zero-Quarantine POSIX Installer (install.sh) ───────────────────


def test_posix_installer_script_contract_and_lf_endings():
    installer = REPO_ROOT / "packaging" / "posix" / "install.sh"
    assert installer.is_file()
    raw = installer.read_bytes()
    assert b"\r\n" not in raw, "POSIX installer must use LF line endings"
    text = raw.decode("utf-8")
    assert text.startswith("#!/usr/bin/env sh\n")
    assert "macos-arm64|macos-x64|linux-x64" in text
    assert "SHA-256 checksum mismatch" in text
    assert "Tourenbuch light.command" in text
    assert "TB6.sqlite" in text


def _serve_directory_over_http(directory: Path):
    class QuietHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(directory), **kwargs)

        def log_message(self, format, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, server.server_address[1]


def _make_fake_posix_release_tarball(dest_dir: Path, version: str, target: str, marker: str) -> tuple[Path, Path]:
    root = f"tblight-{version}-{target}"
    tar_path = dest_dir / f"{root}.tar.gz"
    stage = dest_dir / f"stage-{version}-{target}-{marker}"
    stage.mkdir(parents=True)
    launcher = stage / "tblight"
    launcher.write_text(f"#!/usr/bin/env sh\necho '{marker}'\n", encoding="utf-8", newline="\n")
    launcher.chmod(0o755)
    (stage / "marker.txt").write_text(marker, encoding="utf-8")

    with tarfile.open(tar_path, "w:gz") as tf:
        tf.add(stage, arcname=root)

    digest = hashlib.sha256(tar_path.read_bytes()).hexdigest()
    sha_path = Path(f"{tar_path}.sha256")
    sha_path.write_text(f"{digest}  {tar_path.name}\n", encoding="utf-8")
    return tar_path, sha_path


@pytest.mark.skipif(sys.platform.startswith("win"), reason="POSIX install.sh end-to-end test runs on Linux/macOS")
def test_posix_installer_end_to_end_install_upgrade_and_checksum_guard(tmp_path: Path):
    installer = REPO_ROOT / "packaging" / "posix" / "install.sh"
    syntax = subprocess.run(["sh", "-n", str(installer)], capture_output=True, text=True, check=False)
    assert syntax.returncode == 0, f"POSIX syntax error in install.sh: {syntax.stderr}"

    http_dir = tmp_path / "http"
    http_dir.mkdir()
    _make_fake_posix_release_tarball(http_dir, "v1.2.0", "macos-arm64", "release-v1.2.0")
    _make_fake_posix_release_tarball(http_dir, "v1.2.1", "macos-arm64", "release-v1.2.1")
    _, bad_sha = _make_fake_posix_release_tarball(http_dir, "v1.2.2", "macos-arm64", "release-bad")
    bad_sha.write_text(f"{'0' * 64}  tblight-v1.2.2-macos-arm64.tar.gz\n", encoding="utf-8")

    server, port = _serve_directory_over_http(http_dir)
    try:
        fake_home = tmp_path / "user home"
        install_dir = fake_home / "Applications" / "TourenbuchLight"
        bin_dir = fake_home / ".local" / "bin"
        apps_dir = fake_home / "Applications"

        base_env = dict(os.environ)
        base_env.update(
            {
                "HOME": str(fake_home),
                "TB_OS": "Darwin",
                "TB_ARCH": "arm64",
                "TB_BASE_URL": f"http://127.0.0.1:{port}",
                "TB_INSTALL_DIR": str(install_dir),
                "TB_BIN_DIR": str(bin_dir),
                "TB_APPLICATIONS_DIR": str(apps_dir),
            }
        )

        # 1. Fresh install on macOS creates install_dir, ~/.local/bin/tblight symlink, and clickable .command
        env1 = {**base_env, "TB_VERSION": "v1.2.0"}
        r1 = subprocess.run(["sh", str(installer)], env=env1, capture_output=True, text=True, timeout=20, check=False)
        assert r1.returncode == 0, f"Install failed:\n{r1.stdout}\n{r1.stderr}"
        assert (install_dir / "marker.txt").read_text(encoding="utf-8") == "release-v1.2.0"
        assert (bin_dir / "tblight").is_symlink()
        cmd_file = apps_dir / "Tourenbuch light.command"
        assert cmd_file.is_file()
        assert os.access(cmd_file, os.X_OK)
        run_cmd = subprocess.run([str(cmd_file)], capture_output=True, text=True, timeout=10, check=False)
        assert run_cmd.returncode == 0
        assert run_cmd.stdout.strip() == "release-v1.2.0"

        # Place a portable TB6.sqlite inside install_dir to verify upgrade preserves it
        portable_db = install_dir / "TB6.sqlite"
        portable_db.write_bytes(b"PORTABLE-USER-LOGBOOK")

        # 2. Bad SHA-256 aborts non-zero without touching the existing installation or portable DB
        env_bad = {**base_env, "TB_VERSION": "v1.2.2"}
        r_bad = subprocess.run(
            ["sh", str(installer)], env=env_bad, capture_output=True, text=True, timeout=20, check=False
        )
        assert r_bad.returncode != 0
        assert "checksum mismatch" in r_bad.stderr.lower()
        assert (install_dir / "marker.txt").read_text(encoding="utf-8") == "release-v1.2.0"
        assert portable_db.read_bytes() == b"PORTABLE-USER-LOGBOOK"

        # 3. Valid upgrade replaces app files while preserving portable TB6.sqlite
        env2 = {**base_env, "TB_VERSION": "v1.2.1"}
        r2 = subprocess.run(["sh", str(installer)], env=env2, capture_output=True, text=True, timeout=20, check=False)
        assert r2.returncode == 0, f"Upgrade failed:\n{r2.stdout}\n{r2.stderr}"
        assert (install_dir / "marker.txt").read_text(encoding="utf-8") == "release-v1.2.1"
        assert portable_db.read_bytes() == b"PORTABLE-USER-LOGBOOK"
    finally:
        server.shutdown()
        server.server_close()
