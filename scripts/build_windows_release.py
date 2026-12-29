"""
Tourenbuch light — Reproducible Windows 11 Embeddable Release Assembler

Builds a self-contained portable Windows 11 ZIP package (`tblight-<version>-win64.zip`
plus `.sha256`) backed by the official PSF-signed Python 3.12 Windows embeddable
runtime, pinned prebuilt wheels from `requirements.txt`, static `frontend/dist/`
assets, canonical SQL schema/seed files, and the thin `tblight` CLI/launcher.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from typing import Optional
import urllib.error
import urllib.request
import zipfile

REPO_ROOT = Path(__file__).resolve().parent.parent

# Pinned official PSF-signed Python 3.12 Windows embeddable distribution (64-bit).
# Source SBOM: https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip.spdx.json
PYTHON_EMBED_VERSION = "3.12.10"
PYTHON_EMBED_MINOR = "3.12"
PYTHON_EMBED_URL = (
    f"https://www.python.org/ftp/python/{PYTHON_EMBED_VERSION}/"
    f"python-{PYTHON_EMBED_VERSION}-embed-amd64.zip"
)
PYTHON_EMBED_SHA256 = "4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3"

APP_PYTHON_FILES: tuple[str, ...] = (
    "tblight.py",
    "app.py",
    "api_models.py",
    "backup_db.py",
    "catalog_pkg.py",
    "init_db.py",
    "clean_db.py",
    "fdb_restore.py",
    "migrate_to_sqlite.py",
    "validate_migration_fidelity.py",
)

SCHEMA_FILES: tuple[str, ...] = (
    "schema/schema.sql",
    "schema/seed_reference.sql",
)

LAUNCHER_TEMPLATE = Path("packaging") / "windows" / "tblight.cmd"
FORBIDDEN_ARCHIVE_PATTERNS = ("tb6.sqlite", "node.exe", "npm.cmd", "npx.cmd")


def compute_sha256(file_path: Path) -> str:
    h = hashlib.sha256()
    with file_path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_sha256(file_path: Path, expected_hex: str) -> None:
    actual = compute_sha256(file_path).lower()
    expected = expected_hex.strip().lower()
    if actual != expected:
        raise ValueError(
            f"SHA-256 mismatch for {file_path.name}: expected {expected}, got {actual}"
        )


def write_sha256_file(archive_path: Path) -> Path:
    digest = compute_sha256(archive_path)
    sha_path = Path(f"{archive_path}.sha256")
    sha_path.write_text(f"{digest}  {archive_path.name}\n", encoding="utf-8")
    return sha_path


def download_embed_zip(url: str, dest: Path, expected_sha256: str) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file():
        try:
            verify_sha256(dest, expected_sha256)
            return dest
        except ValueError:
            dest.unlink()

    tmp = dest.with_suffix(".download")
    try:
        with urllib.request.urlopen(url, timeout=120) as resp, tmp.open("wb") as out:
            shutil.copyfileobj(resp, out)
        verify_sha256(tmp, expected_sha256)
        tmp.replace(dest)
    finally:
        if tmp.exists():
            tmp.unlink(missing_ok=True)
    return dest


def configure_pth_file(runtime_dir: Path) -> Path:
    """Configure the embeddable Python `._pth` file for strict host isolation."""
    pth_files = sorted(runtime_dir.glob("python*._pth"))
    if len(pth_files) != 1:
        raise FileNotFoundError(
            f"Expected exactly one python*._pth file in {runtime_dir}, found {len(pth_files)}"
        )
    pth_path = pth_files[0]
    existing_lines = [
        line.strip()
        for line in pth_path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    zip_entry = next((ln for ln in existing_lines if ln.lower().endswith(".zip")), f"{pth_path.stem}.zip")
    isolated_lines = [
        zip_entry,
        ".",
        r"Lib\site-packages",
        r"..\app",
        "import site",
    ]
    pth_path.write_text("\n".join(isolated_lines) + "\n", encoding="utf-8")
    return pth_path


def install_runtime_wheels(
    requirements_path: Path,
    site_packages_dir: Path,
    *,
    python_minor: str = PYTHON_EMBED_MINOR,
) -> None:
    """Install pinned runtime dependencies strictly from prebuilt Windows x64 wheels."""
    site_packages_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable,
        "-m",
        "pip",
        "install",
        "--no-deps",
        "--only-binary=:all:",
        "--platform",
        "win_amd64",
        "--python-version",
        python_minor,
        "--implementation",
        "cp",
        "--target",
        str(site_packages_dir),
        "-r",
        str(requirements_path),
    ]
    result = subprocess.run(cmd, check=False)
    if result.returncode != 0:
        raise RuntimeError(f"pip wheel installation failed with exit code {result.returncode}")


def stage_app_files(
    *,
    repo_root: Path,
    frontend_dist: Path,
    package_root: Path,
) -> None:
    """Stage allowlisted app sources, schema, prebuilt frontend, and Windows launcher."""
    if not (frontend_dist / "index.html").is_file():
        raise FileNotFoundError(
            f"Prebuilt frontend not found at {frontend_dist} (missing index.html). "
            "Run `npm ci && npm run build` in frontend/ first."
        )

    app_dir = package_root / "app"
    app_dir.mkdir(parents=True, exist_ok=True)

    for rel in APP_PYTHON_FILES:
        src = repo_root / rel
        if not src.is_file():
            raise FileNotFoundError(f"Required application file missing: {src}")
        shutil.copy2(src, app_dir / src.name)

    for rel in SCHEMA_FILES:
        src = repo_root / rel
        if not src.is_file():
            raise FileNotFoundError(f"Required schema file missing: {src}")
        dst = app_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)

    dist_dst = app_dir / "frontend" / "dist"
    shutil.copytree(frontend_dist, dist_dst)

    launcher_src = repo_root / LAUNCHER_TEMPLATE
    if not launcher_src.is_file():
        raise FileNotFoundError(f"Windows launcher template missing: {launcher_src}")
    shutil.copy2(launcher_src, package_root / "tblight.cmd")

    license_src = repo_root / "LICENSE"
    if license_src.is_file():
        shutil.copy2(license_src, package_root / "LICENSE")


def _extract_zip_safely(zip_path: Path, dest_dir: Path) -> None:
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_resolved = dest_dir.resolve()
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.infolist():
            target = (dest_dir / member.filename).resolve()
            if not str(target).startswith(str(dest_resolved) + os.sep) and target != dest_resolved:
                raise ValueError(f"Unsafe zip member path: {member.filename}")
        zf.extractall(dest_dir)


def create_deterministic_zip(source_dir: Path, zip_path: Path, *, root_prefix: str) -> Path:
    """Create a compressed ZIP archive with deterministic sorted entries."""
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_zip = zip_path.with_suffix(".zip.tmp")
    files = sorted(p for p in source_dir.rglob("*") if p.is_file())
    try:
        with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            for file_path in files:
                rel = file_path.relative_to(source_dir).as_posix()
                low = rel.lower()
                for forbidden in FORBIDDEN_ARCHIVE_PATTERNS:
                    if low.endswith(forbidden) or f"/{forbidden}" in low:
                        raise RuntimeError(f"Forbidden file staged for release archive: {rel}")
                zf.write(file_path, arcname=f"{root_prefix}/{rel}")
        tmp_zip.replace(zip_path)
    finally:
        if tmp_zip.exists():
            tmp_zip.unlink(missing_ok=True)
    return zip_path


def normalize_version_tag(version: str) -> str:
    clean = version.strip()
    if not clean:
        raise ValueError("Version string must be non-empty.")
    return clean if clean.startswith("v") else f"v{clean}"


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
    """Assemble `tblight-<version>-win64.zip` and its `.sha256` file."""
    tag = normalize_version_tag(version)
    dist_path = (repo_root / "frontend" / "dist") if frontend_dist is None else Path(frontend_dist)
    req_path = (repo_root / "requirements.txt") if requirements_path is None else Path(requirements_path)
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    root_prefix = f"tblight-{tag}-win64"
    zip_path = out_dir / f"{root_prefix}.zip"

    if embed_zip is not None:
        embed_path = Path(embed_zip)
        verify_sha256(embed_path, embed_sha256)
    else:
        cache_path = out_dir / f"python-{PYTHON_EMBED_VERSION}-embed-amd64.zip"
        embed_path = download_embed_zip(embed_url, cache_path, embed_sha256)

    with tempfile.TemporaryDirectory(prefix="tblight-stage-") as tmp_dir:
        pkg_root = Path(tmp_dir) / root_prefix
        runtime_dir = pkg_root / "runtime"

        _extract_zip_safely(embed_path, runtime_dir)
        configure_pth_file(runtime_dir)

        if not skip_pip:
            install_runtime_wheels(
                req_path,
                runtime_dir / "Lib" / "site-packages",
                python_minor=python_minor,
            )

        stage_app_files(
            repo_root=repo_root,
            frontend_dist=dist_path,
            package_root=pkg_root,
        )

        create_deterministic_zip(pkg_root, zip_path, root_prefix=root_prefix)

    sha_path = write_sha256_file(zip_path)
    return zip_path, sha_path


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _terminate_process_tree(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    if sys.platform.startswith("win"):
        subprocess.run(
            ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    else:
        proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=5)


def smoke_test_release(zip_path: Path, *, timeout: float = 30.0) -> None:
    """Extract a built Windows release archive and verify end-to-end runtime behavior."""
    if not sys.platform.startswith("win"):
        raise RuntimeError("Windows release smoke test must be executed on Windows.")

    with tempfile.TemporaryDirectory(prefix="tblight-smoke-") as tmp:
        tmp_path = Path(tmp)
        extract_dir = tmp_path / "extracted"
        _extract_zip_safely(zip_path, extract_dir)

        roots = [p for p in extract_dir.iterdir() if p.is_dir()]
        if len(roots) != 1:
            raise AssertionError(f"Expected single top-level directory in zip, found {roots}")
        pkg_root = roots[0]

        launcher = pkg_root / "tblight.cmd"
        assert launcher.is_file(), "tblight.cmd missing from archive"
        assert (pkg_root / "runtime" / "python.exe").is_file(), "runtime/python.exe missing"
        assert not any(p.name.lower() == "tb6.sqlite" for p in pkg_root.rglob("*")), (
            "Archive must not contain a pre-created TB6.sqlite"
        )

        # Create a hostile PYTHONPATH with a broken fastapi.py to prove ._pth isolation
        hostile_dir = tmp_path / "hostile_pythonpath"
        hostile_dir.mkdir()
        (hostile_dir / "fastapi.py").write_text(
            'raise RuntimeError("Host PYTHONPATH leaked into bundled runtime!")\n',
            encoding="utf-8",
        )

        isolated_appdata = tmp_path / "LocalAppData"
        isolated_appdata.mkdir()
        env = dict(os.environ)
        env["LOCALAPPDATA"] = str(isolated_appdata)
        env["PYTHONPATH"] = str(hostile_dir)
        env.pop("TB_DB_PATH", None)

        # 1. Verify top-level and subcommand --help under isolated runtime
        for help_args in (["--help"], ["init", "--help"], ["migrate", "--help"]):
            res = subprocess.run(
                ["cmd", "/c", str(launcher), *help_args],
                env=env,
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )
            if res.returncode != 0:
                raise AssertionError(
                    f"Launcher {' '.join(help_args)} failed ({res.returncode}):\n{res.stdout}\n{res.stderr}"
                )

        # 2. Start packaged server on a free port; confirm first-run DB bootstrap + HTTP 200
        port = _find_free_port()
        proc = subprocess.Popen(
            ["cmd", "/c", str(launcher), "serve", "--no-browser", "--port", str(port)],
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        try:
            deadline = time.monotonic() + timeout
            base_url = f"http://127.0.0.1:{port}"
            ready = False
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    output = proc.stdout.read() if proc.stdout else ""
                    raise AssertionError(f"Packaged server exited early ({proc.returncode}):\n{output}")
                try:
                    with urllib.request.urlopen(f"{base_url}/api/stats", timeout=1.0) as resp:
                        if resp.status == 200:
                            stats_data = json.loads(resp.read().decode("utf-8"))
                            assert "summary" in stats_data, f"Unexpected /api/stats payload: {stats_data}"
                            ready = True
                            break
                except (urllib.error.URLError, TimeoutError, OSError, ValueError):
                    time.sleep(0.25)

            if not ready:
                raise AssertionError(f"Packaged server did not become ready on {base_url} within {timeout}s")

            # Verify SPA index HTML is served on /
            with urllib.request.urlopen(f"{base_url}/", timeout=5.0) as resp:
                assert resp.status == 200
                html = resp.read().decode("utf-8", errors="replace").lower()
                assert "<html" in html or "<!doctype html" in html

            # Verify canonical 47-table DB was auto-created in isolated LOCALAPPDATA
            expected_db = isolated_appdata / "TourenbuchLight" / "TB6.sqlite"
            assert expected_db.is_file(), f"Expected auto-initialized DB at {expected_db}"
            con = sqlite3.connect(expected_db)
            try:
                tables = con.execute(
                    "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                ).fetchone()[0]
                assert tables == 47, f"Expected 47 canonical tables, found {tables}"
            finally:
                con.close()

            # 3. Verify running-instance detection on a second launch
            second = subprocess.run(
                ["cmd", "/c", str(launcher), "serve", "--no-browser", "--port", str(port)],
                env=env,
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            if second.returncode != 0 or "already running" not in second.stdout.lower():
                raise AssertionError(
                    f"Second launch did not detect running instance (rc={second.returncode}):\n"
                    f"stdout={second.stdout}\nstderr={second.stderr}"
                )
        finally:
            _terminate_process_tree(proc)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="build_windows_release.py",
        description="Assemble and optionally smoke-test a Windows 11 embeddable release ZIP.",
    )
    parser.add_argument("--version", default="v0.0.0-dev", help="Release version tag (e.g. v0.1.0)")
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
