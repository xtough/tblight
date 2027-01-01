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

import build_release as br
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
        assert f"{prefix}app/bdb_klf.py" in names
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


# ── Task 3.1 & 3.2: GitHub Actions CI & Release Workflow Contracts ───────────


def test_ci_workflow_runs_wheel_check_and_lightweight_platform_tests():
    ci_path = REPO_ROOT / ".github" / "workflows" / "ci.yml"
    assert ci_path.is_file()
    text = ci_path.read_text(encoding="utf-8")

    assert "scripts/build_release.py --check-wheels" in text
    assert "platform-test:" in text
    assert "windows-latest" in text
    assert "macos" in text
    assert "pytest test_tblight_cli.py test_release_packaging.py -v" in text
    # CI must NOT assemble release packages or download standalone runtimes
    assert "--smoke-test" not in text


def test_release_workflow_triggers_gates_and_permissions():
    wf_path = REPO_ROOT / ".github" / "workflows" / "release.yml"
    assert wf_path.is_file()
    text = wf_path.read_text(encoding="utf-8")

    # Strict v* tag trigger (never matches catalog-* tags) + manual workflow_dispatch dry run
    assert '- "v*"' in text
    assert "workflow_dispatch:" in text
    assert "include_macos_x64:" in text

    # Multi-OS parallel package matrix + dedicated optional macos-x64 job
    assert "needs: test" in text
    assert "needs: [test, frontend]" in text
    assert "target: win64" in text
    assert "os: windows-latest" in text
    assert "target: linux-x64" in text
    assert "os: ubuntu-latest" in text
    assert "target: macos-arm64" in text
    assert "os: macos" in text
    assert "package-macos-x64:" in text
    assert "runs-on: macos-15-intel" in text
    assert "scripts/build_release.py" in text
    assert "--smoke-test" in text
    assert "pattern: release-assets-*" in text
    assert "merge-multiple: true" in text
    assert "packaging/posix/install.sh release-assets/install.sh" in text
    assert "needs: [package, package-macos-x64]" in text
    assert "startsWith(github.ref, 'refs/tags/v')" in text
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


# ── Task 2.1 & 2.2: Cross-Platform Release Assembler & Smoke Isolation ───────


def _make_fake_pbs_tar_gz(path: Path, lib_ext: str = "so") -> str:
    import io

    with tarfile.open(path, "w:gz") as tf:
        py_bin = tarfile.TarInfo("python/bin/python3.12")
        py_bytes = b"#!/fake-elf-or-macho-python3.12\n"
        py_bin.size = len(py_bytes)
        py_bin.mode = 0o755
        tf.addfile(py_bin, io.BytesIO(py_bytes))

        py_link = tarfile.TarInfo("python/bin/python3")
        py_link.type = tarfile.SYMTYPE
        py_link.linkname = "python3.12"
        py_link.mode = 0o777
        tf.addfile(py_link)

        lib_real = tarfile.TarInfo(f"python/lib/libpython3.12.{lib_ext}.1.0")
        lib_bytes = b"fake-libpython"
        lib_real.size = len(lib_bytes)
        lib_real.mode = 0o755
        tf.addfile(lib_real, io.BytesIO(lib_bytes))

        lib_link = tarfile.TarInfo(f"python/lib/libpython3.12.{lib_ext}")
        lib_link.type = tarfile.SYMTYPE
        lib_link.linkname = f"libpython3.12.{lib_ext}.1.0"
        lib_link.mode = 0o777
        tf.addfile(lib_link)

        sp_dir = tarfile.TarInfo("python/lib/python3.12/site-packages")
        sp_dir.type = tarfile.DIRTYPE
        sp_dir.mode = 0o755
        tf.addfile(sp_dir)

    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.parametrize(
    ("target", "lib_ext"),
    [
        ("linux-x64", "so"),
        ("macos-arm64", "dylib"),
        ("macos-x64", "dylib"),
    ],
)
def test_build_posix_release_tar_gz_preserves_symlinks_modes_pth_and_sha256(
    tmp_path: Path, target: str, lib_ext: str
):
    fake_pbs = tmp_path / f"pbs-{target}.tar.gz"
    pbs_sha = _make_fake_pbs_tar_gz(fake_pbs, lib_ext=lib_ext)
    fake_dist = _make_fake_frontend_dist(tmp_path / f"dist-{target}")
    out_dir = tmp_path / f"out-{target}"

    tar_path, sha_path = br.build_release(
        target=target,
        version="1.2.0",
        output_dir=out_dir,
        repo_root=REPO_ROOT,
        frontend_dist=fake_dist,
        runtime_archive=fake_pbs,
        runtime_sha256=pbs_sha,
        skip_pip=True,
    )

    assert tar_path == out_dir / f"tblight-v1.2.0-{target}.tar.gz"
    assert sha_path == out_dir / f"tblight-v1.2.0-{target}.tar.gz.sha256"
    assert tar_path.is_file()
    assert sha_path.is_file()

    digest_hex, filename = sha_path.read_text(encoding="utf-8").strip().split()
    assert filename == tar_path.name
    assert digest_hex == br.compute_sha256(tar_path)

    prefix = f"tblight-v1.2.0-{target}/"
    with tarfile.open(tar_path, "r:gz") as tf:
        members = {m.name: m for m in tf.getmembers()}

        # Launcher present, executable (0755), pure LF
        launcher = members[f"{prefix}tblight"]
        assert launcher.isfile()
        assert (launcher.mode & 0o777) == 0o755
        launcher_bytes = tf.extractfile(launcher).read()
        assert b"\r\n" not in launcher_bytes
        assert b"python3" in launcher_bytes

        # Runtime unwrapped from python/ into runtime/ with symlinks & executable bits preserved
        py_bin = members[f"{prefix}runtime/bin/python3.12"]
        assert py_bin.isfile()
        assert (py_bin.mode & 0o777) == 0o755

        py_link = members[f"{prefix}runtime/bin/python3"]
        assert py_link.issym()
        assert py_link.linkname == "python3.12"

        lib_link = members[f"{prefix}runtime/lib/libpython3.12.{lib_ext}"]
        assert lib_link.issym()
        assert lib_link.linkname == f"libpython3.12.{lib_ext}.1.0"

        # Isolated -I .pth file pointing to ../../../../app
        pth_member = members[f"{prefix}runtime/lib/python3.12/site-packages/tblight_app.pth"]
        assert tf.extractfile(pth_member).read().decode("utf-8") == "../../../../app\n"

        # App, schema, frontend assets, LICENSE included
        assert f"{prefix}LICENSE" in members
        assert f"{prefix}app/tblight.py" in members
        assert f"{prefix}app/app.py" in members
        assert f"{prefix}app/migrate_to_sqlite.py" in members
        assert f"{prefix}app/schema/schema.sql" in members
        assert f"{prefix}app/schema/seed_reference.sql" in members
        assert f"{prefix}app/frontend/dist/index.html" in members

        # No TB6.sqlite, no Node.js, no __pycache__, no tests
        for name in members:
            low = name.lower()
            assert not low.endswith("tb6.sqlite")
            assert "/bin/node" not in low
            assert "node.exe" not in low
            assert "__pycache__" not in low
            assert "/test_" not in low


def test_build_posix_release_rejects_sha256_mismatch(tmp_path: Path):
    fake_pbs = tmp_path / "pbs.tar.gz"
    _make_fake_pbs_tar_gz(fake_pbs)
    fake_dist = _make_fake_frontend_dist(tmp_path / "dist")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        br.build_release(
            target="linux-x64",
            version="v1.2.0",
            output_dir=tmp_path / "out",
            repo_root=REPO_ROOT,
            frontend_dist=fake_dist,
            runtime_archive=fake_pbs,
            runtime_sha256="0" * 64,
            skip_pip=True,
        )


def test_create_deterministic_tar_gz_blocks_forbidden_files(tmp_path: Path):
    stage = tmp_path / "stage"
    (stage / "bin").mkdir(parents=True)
    (stage / "TB6.sqlite").write_bytes(b"SQLite format 3\x00")
    with pytest.raises(RuntimeError, match="Forbidden file"):
        br.create_deterministic_tar_gz(stage, tmp_path / "bad.tar.gz", root_prefix="tblight-v1.2.0-linux-x64")

    stage2 = tmp_path / "stage2"
    (stage2 / "runtime" / "bin").mkdir(parents=True)
    (stage2 / "runtime" / "bin" / "node").write_bytes(b"elf")
    with pytest.raises(RuntimeError, match="Forbidden file"):
        br.create_deterministic_tar_gz(stage2, tmp_path / "bad2.tar.gz", root_prefix="tblight-v1.2.0-linux-x64")


def test_extract_tar_safely_rejects_traversal_and_escaping_symlink(tmp_path: Path):
    import io

    bad_traversal = tmp_path / "traversal.tar.gz"
    with tarfile.open(bad_traversal, "w:gz") as tf:
        ti = tarfile.TarInfo("../escape.txt")
        ti.size = 3
        tf.addfile(ti, io.BytesIO(b"bad"))
    with pytest.raises(ValueError, match="Unsafe tar member"):
        br._extract_tar_safely(bad_traversal, tmp_path / "dest1")

    bad_symlink = tmp_path / "symlink.tar.gz"
    with tarfile.open(bad_symlink, "w:gz") as tf:
        ti = tarfile.TarInfo("python/bin/evil")
        ti.type = tarfile.SYMTYPE
        ti.linkname = "../../../../etc/passwd"
        tf.addfile(ti)
    with pytest.raises(ValueError, match="Escaping symlink"):
        br._extract_tar_safely(bad_symlink, tmp_path / "dest2", strip_prefix="python")


def test_check_target_wheels_runs_dry_run_for_all_targets_and_reports_failing_target(tmp_path: Path):
    req = REPO_ROOT / "requirements.txt"
    calls: list[list[str]] = []

    def ok_runner(cmd, *, check):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, returncode=0)

    checked = br.check_target_wheels(req, runner=ok_runner)
    assert checked == ["win64", "linux-x64", "macos-arm64", "macos-x64"]
    assert len(calls) == 4
    platforms = [c[c.index("--platform") + 1] for c in calls]
    assert platforms == ["win_amd64", "manylinux2014_x86_64", "macosx_11_0_arm64", "macosx_10_12_x86_64"]
    for c in calls:
        assert "--dry-run" in c
        assert "--ignore-installed" in c
        assert "--only-binary=:all:" in c

    def fail_on_macos(cmd, *, check):
        plat = cmd[cmd.index("--platform") + 1]
        rc = 1 if plat == "macosx_10_12_x86_64" else 0
        return subprocess.CompletedProcess(cmd, returncode=rc)

    with pytest.raises(RuntimeError, match="macos-x64"):
        br.check_target_wheels(req, runner=fail_on_macos)


def test_detect_host_target_and_isolated_smoke_env(tmp_path: Path):
    assert br.detect_host_target(platform="win32", machine="AMD64") == "win64"
    assert br.detect_host_target(platform="linux", machine="x86_64") == "linux-x64"
    assert br.detect_host_target(platform="darwin", machine="arm64") == "macos-arm64"
    assert br.detect_host_target(platform="darwin", machine="x86_64") == "macos-x64"

    hostile = tmp_path / "hostile"
    base = {"TB_DB_PATH": "/should/be/cleared", "PATH": "/usr/bin"}

    env_win, db_win = br.isolated_smoke_env(base, isolated_root=tmp_path / "w", hostile_pythonpath=hostile, platform="win32")
    assert "TB_DB_PATH" not in env_win and env_win["PYTHONPATH"] == str(hostile)
    assert db_win == tmp_path / "w" / "LocalAppData" / "TourenbuchLight" / "TB6.sqlite"

    env_mac, db_mac = br.isolated_smoke_env(base, isolated_root=tmp_path / "m", hostile_pythonpath=hostile, platform="darwin")
    assert env_mac["HOME"] == str(tmp_path / "m" / "home")
    assert db_mac == tmp_path / "m" / "home" / "Library" / "Application Support" / "TourenbuchLight" / "TB6.sqlite"

    env_lin, db_lin = br.isolated_smoke_env(base, isolated_root=tmp_path / "l", hostile_pythonpath=hostile, platform="linux")
    assert env_lin["XDG_DATA_HOME"] == str(tmp_path / "l" / "xdg_data")
    assert db_lin == tmp_path / "l" / "xdg_data" / "tourenbuch-light" / "TB6.sqlite"
