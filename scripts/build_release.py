"""
Tourenbuch light — Cross-Platform Reproducible Release Assembler & Smoke Tester

Builds self-contained, offline-ready release archives (+ `.sha256` checksums):
  - `win64`:       `tblight-<version>-win64.zip`       (official PSF-signed Python 3.12 embeddable ZIP)
  - `linux-x64`:   `tblight-<version>-linux-x64.tar.gz`  (pinned astral-sh/python-build-standalone 3.12)
  - `macos-arm64`: `tblight-<version>-macos-arm64.tar.gz` (pinned astral-sh/python-build-standalone 3.12)
  - `macos-x64`:   `tblight-<version>-macos-x64.tar.gz`   (pinned astral-sh/python-build-standalone 3.12)

Each archive bundles prebuilt static `frontend/dist/` assets (no Node.js), canonical
SQL schema/seed files (never a pre-created `TB6.sqlite`), pinned prebuilt binary wheels
from `requirements.txt`, an isolated Python runtime, and the thin `tblight` launcher.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import platform as py_platform
import shutil
import socket
import sqlite3
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
from typing import Mapping, Optional, Sequence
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

# Pinned astral-sh/python-build-standalone relocatable CPython 3.12 runtimes (install_only_stripped).
PBS_RELEASE_TAG = "20261215"
PBS_PYTHON_VERSION = "3.12.16"
PBS_PYTHON_MINOR = "3.12"


@dataclass(frozen=True)
class TargetSpec:
    """Declarative packaging specification for a single OS/architecture target."""

    name: str
    os_family: str  # "windows" | "linux" | "macos"
    archive_format: str  # "zip" | "tar.gz"
    runtime_kind: str  # "windows-embed-zip" | "pbs-tar-gz"
    runtime_version: str
    python_minor: str
    runtime_filename: str
    runtime_url: str
    runtime_sha256: str
    pip_platform: str
    site_packages_relpath: tuple[str, ...]
    launcher_template: Path
    launcher_name: str


TARGET_SPECS: dict[str, TargetSpec] = {
    "win64": TargetSpec(
        name="win64",
        os_family="windows",
        archive_format="zip",
        runtime_kind="windows-embed-zip",
        runtime_version=PYTHON_EMBED_VERSION,
        python_minor=PYTHON_EMBED_MINOR,
        runtime_filename=f"python-{PYTHON_EMBED_VERSION}-embed-amd64.zip",
        runtime_url=PYTHON_EMBED_URL,
        runtime_sha256=PYTHON_EMBED_SHA256,
        pip_platform="win_amd64",
        site_packages_relpath=("Lib", "site-packages"),
        launcher_template=Path("packaging") / "windows" / "tblight.cmd",
        launcher_name="tblight.cmd",
    ),
    "linux-x64": TargetSpec(
        name="linux-x64",
        os_family="linux",
        archive_format="tar.gz",
        runtime_kind="pbs-tar-gz",
        runtime_version=f"{PBS_PYTHON_VERSION}+{PBS_RELEASE_TAG}",
        python_minor=PBS_PYTHON_MINOR,
        runtime_filename=f"cpython-{PBS_PYTHON_VERSION}+{PBS_RELEASE_TAG}-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz",
        runtime_url=(
            f"https://github.com/astral-sh/python-build-standalone/releases/download/{PBS_RELEASE_TAG}/"
            f"cpython-{PBS_PYTHON_VERSION}%2B{PBS_RELEASE_TAG}-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz"
        ),
        runtime_sha256="482ab7e324d42b0701f9ae88a8a86e9591b84a9a89d69e91d760796474609aad",
        pip_platform="manylinux2014_x86_64",
        site_packages_relpath=("lib", f"python{PBS_PYTHON_MINOR}", "site-packages"),
        launcher_template=Path("packaging") / "posix" / "tblight",
        launcher_name="tblight",
    ),
    "macos-arm64": TargetSpec(
        name="macos-arm64",
        os_family="macos",
        archive_format="tar.gz",
        runtime_kind="pbs-tar-gz",
        runtime_version=f"{PBS_PYTHON_VERSION}+{PBS_RELEASE_TAG}",
        python_minor=PBS_PYTHON_MINOR,
        runtime_filename=f"cpython-{PBS_PYTHON_VERSION}+{PBS_RELEASE_TAG}-aarch64-apple-darwin-install_only_stripped.tar.gz",
        runtime_url=(
            f"https://github.com/astral-sh/python-build-standalone/releases/download/{PBS_RELEASE_TAG}/"
            f"cpython-{PBS_PYTHON_VERSION}%2B{PBS_RELEASE_TAG}-aarch64-apple-darwin-install_only_stripped.tar.gz"
        ),
        runtime_sha256="608715a9847420a9928bdf8d2fb8138b85fdd688880a5f957c25513160597255",
        pip_platform="macosx_11_0_arm64",
        site_packages_relpath=("lib", f"python{PBS_PYTHON_MINOR}", "site-packages"),
        launcher_template=Path("packaging") / "posix" / "tblight",
        launcher_name="tblight",
    ),
    "macos-x64": TargetSpec(
        name="macos-x64",
        os_family="macos",
        archive_format="tar.gz",
        runtime_kind="pbs-tar-gz",
        runtime_version=f"{PBS_PYTHON_VERSION}+{PBS_RELEASE_TAG}",
        python_minor=PBS_PYTHON_MINOR,
        runtime_filename=f"cpython-{PBS_PYTHON_VERSION}+{PBS_RELEASE_TAG}-x86_64-apple-darwin-install_only_stripped.tar.gz",
        runtime_url=(
            f"https://github.com/astral-sh/python-build-standalone/releases/download/{PBS_RELEASE_TAG}/"
            f"cpython-{PBS_PYTHON_VERSION}%2B{PBS_RELEASE_TAG}-x86_64-apple-darwin-install_only_stripped.tar.gz"
        ),
        runtime_sha256="c6383b7e07bfda82bde259e716b1a66b57e794601bc883c4a60a14d5685fa995",
        pip_platform="macosx_10_12_x86_64",
        site_packages_relpath=("lib", f"python{PBS_PYTHON_MINOR}", "site-packages"),
        launcher_template=Path("packaging") / "posix" / "tblight",
        launcher_name="tblight",
    ),
}

APP_PYTHON_FILES: tuple[str, ...] = (
    "tblight.py",
    "app.py",
    "api_models.py",
    "backup_db.py",
    "catalog_pkg.py",
    "bdb_klf.py",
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

FORBIDDEN_ARCHIVE_PATTERNS = ("tb6.sqlite", "node.exe", "npm.cmd", "npx.cmd", "/bin/node", "/bin/npm", "/bin/npx")
POSIX_APP_PTH_NAME = "tblight_app.pth"
POSIX_APP_PTH_CONTENT = "../../../../app\n"


def detect_host_target(*, platform: Optional[str] = None, machine: Optional[str] = None) -> str:
    """Detect the default TARGET_SPECS key matching the current host OS and architecture."""
    plat = sys.platform if platform is None else platform
    arch = (py_platform.machine() if machine is None else machine).lower()

    if plat.startswith("win"):
        return "win64"
    if plat == "darwin":
        if arch in ("arm64", "aarch64"):
            return "macos-arm64"
        if arch in ("x86_64", "amd64"):
            return "macos-x64"
        raise ValueError(f"Unsupported macOS architecture: {arch}")
    if plat.startswith("linux"):
        if arch in ("x86_64", "amd64"):
            return "linux-x64"
        raise ValueError(f"Unsupported Linux architecture: {arch}")
    raise ValueError(f"Unsupported host platform: {plat} ({arch})")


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


def download_verified_file(url: str, dest: Path, expected_sha256: str) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file():
        try:
            verify_sha256(dest, expected_sha256)
            return dest
        except ValueError:
            dest.unlink()

    tmp = dest.with_suffix(dest.suffix + ".download")
    try:
        with urllib.request.urlopen(url, timeout=180) as resp, tmp.open("wb") as out:
            shutil.copyfileobj(resp, out)
        verify_sha256(tmp, expected_sha256)
        tmp.replace(dest)
    finally:
        if tmp.exists():
            tmp.unlink(missing_ok=True)
    return dest


def configure_windows_pth_file(runtime_dir: Path) -> Path:
    """Configure the Windows embeddable Python `._pth` file for strict host isolation."""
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


def configure_posix_app_pth(site_packages_dir: Path) -> Path:
    """Write `tblight_app.pth` so `python3 -I` resolves `app/` cleanly in server & subprocesses."""
    site_packages_dir.mkdir(parents=True, exist_ok=True)
    pth_path = site_packages_dir / POSIX_APP_PTH_NAME
    pth_path.write_text(POSIX_APP_PTH_CONTENT, encoding="utf-8", newline="\n")
    return pth_path


def install_runtime_wheels(
    requirements_path: Path,
    site_packages_dir: Path,
    *,
    pip_platform: str,
    python_minor: str,
) -> None:
    """Install pinned runtime dependencies strictly from prebuilt target binary wheels."""
    site_packages_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable,
        "-m",
        "pip",
        "install",
        "--only-binary=:all:",
        "--platform",
        pip_platform,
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
        raise RuntimeError(
            f"pip wheel installation failed for platform '{pip_platform}' with exit code {result.returncode}"
        )


def check_target_wheels(
    requirements_path: Path,
    targets: Optional[Sequence[str]] = None,
    *,
    runner=subprocess.run,
) -> list[str]:
    """Dry-run `pip install --only-binary=:all:` across targets to catch missing wheels early."""
    target_names = list(TARGET_SPECS.keys()) if targets is None else list(targets)
    checked: list[str] = []
    for name in target_names:
        if name not in TARGET_SPECS:
            raise ValueError(f"Unknown release target '{name}'. Supported: {', '.join(TARGET_SPECS)}")
        spec = TARGET_SPECS[name]
        cmd = [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--dry-run",
            "--ignore-installed",
            "--only-binary=:all:",
            "--platform",
            spec.pip_platform,
            "--python-version",
            spec.python_minor,
            "--implementation",
            "cp",
            "-r",
            str(requirements_path),
        ]
        result = runner(cmd, check=False)
        if result.returncode != 0:
            raise RuntimeError(
                f"Binary wheel check failed for target '{spec.name}' (platform={spec.pip_platform}, "
                f"python={spec.python_minor}) with exit code {result.returncode}"
            )
        checked.append(spec.name)
    return checked


def stage_app_files(
    *,
    repo_root: Path,
    frontend_dist: Path,
    package_root: Path,
    spec: TargetSpec,
) -> None:
    """Stage allowlisted app sources, schema, prebuilt frontend, and OS launcher."""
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

    launcher_src = repo_root / spec.launcher_template
    if not launcher_src.is_file():
        raise FileNotFoundError(f"Launcher template missing for {spec.name}: {launcher_src}")
    launcher_dst = package_root / spec.launcher_name
    if spec.os_family == "windows":
        shutil.copy2(launcher_src, launcher_dst)
    else:
        # Enforce LF line endings and executable bit for POSIX launchers even if checked out on Windows
        raw = launcher_src.read_bytes().replace(b"\r\n", b"\n")
        launcher_dst.write_bytes(raw)
        launcher_dst.chmod(0o755)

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


def _strip_tar_prefix(member_name: str, strip_prefix: Optional[str]) -> Optional[str]:
    cleaned = member_name.lstrip("./")
    if not cleaned:
        return None
    if strip_prefix:
        prefix = strip_prefix.strip("/")
        if cleaned == prefix:
            return None
        if cleaned.startswith(prefix + "/"):
            cleaned = cleaned[len(prefix) + 1 :]
    return cleaned or None


def _is_within(child: Path, parent: Path) -> bool:
    child_resolved = child.resolve()
    parent_resolved = parent.resolve()
    return child_resolved == parent_resolved or str(child_resolved).startswith(str(parent_resolved) + os.sep)


def _extract_tar_safely(
    tar_path: Path,
    dest_dir: Path,
    *,
    strip_prefix: Optional[str] = None,
) -> tuple[dict[str, str], dict[str, int]]:
    """Safely extract a `.tar.gz` archive with path-traversal and link-escape checks.

    Returns `(symlinks_map, modes_map)` keyed by POSIX relative path inside `dest_dir`.
    If the host OS lacks symlink privileges (e.g. unprivileged Windows unit tests),
    symlinks are still recorded in `symlinks_map` so downstream `.tar.gz` assembly
    preserves exact `SYMTYPE` entries.
    """
    dest_dir.mkdir(parents=True, exist_ok=True)
    symlinks_map: dict[str, str] = {}
    modes_map: dict[str, int] = {}

    with tarfile.open(tar_path, "r:*") as tf:
        for member in tf.getmembers():
            raw_name = member.name
            if raw_name.startswith("/") or raw_name.startswith("\\"):
                raise ValueError(f"Unsafe absolute tar member path: {raw_name}")
            if ".." in Path(raw_name).parts:
                raise ValueError(f"Unsafe tar member traversal path: {raw_name}")
            if member.isdev() or member.isfifo():
                raise ValueError(f"Unsupported special tar member: {raw_name}")

            rel_name = _strip_tar_prefix(raw_name, strip_prefix)
            if rel_name is None:
                continue

            target = dest_dir / Path(rel_name)
            if not _is_within(target, dest_dir):
                raise ValueError(f"Unsafe tar member outside destination: {raw_name}")

            rel_posix = Path(rel_name).as_posix()
            mode = stat.S_IMODE(member.mode) if member.mode else 0o644

            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
                modes_map[rel_posix] = mode or 0o755
            elif member.issym():
                link_target = member.linkname
                if link_target.startswith("/") or link_target.startswith("\\"):
                    raise ValueError(f"Unsafe absolute symlink in tar: {raw_name} -> {link_target}")
                resolved_link = target.parent / link_target
                if not _is_within(resolved_link, dest_dir):
                    raise ValueError(f"Escaping symlink in tar: {raw_name} -> {link_target}")
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.exists() or target.is_symlink():
                    target.unlink()
                symlinks_map[rel_posix] = link_target
                try:
                    os.symlink(link_target, target)
                except OSError:
                    # Unprivileged Windows cannot create symlinks; preserved via symlinks_map
                    pass
            elif member.islnk():
                link_rel = _strip_tar_prefix(member.linkname, strip_prefix)
                if not link_rel:
                    raise ValueError(f"Invalid hardlink in tar: {raw_name} -> {member.linkname}")
                link_src = dest_dir / Path(link_rel)
                if not _is_within(link_src, dest_dir):
                    raise ValueError(f"Escaping hardlink in tar: {raw_name} -> {member.linkname}")
                target.parent.mkdir(parents=True, exist_ok=True)
                if link_src.is_file():
                    shutil.copy2(link_src, target)
                    modes_map[rel_posix] = mode
            elif member.isfile():
                target.parent.mkdir(parents=True, exist_ok=True)
                extracted = tf.extractfile(member)
                if extracted is None:
                    raise ValueError(f"Could not read tar file member: {raw_name}")
                with extracted, target.open("wb") as out:
                    shutil.copyfileobj(extracted, out)
                modes_map[rel_posix] = mode
                if not sys.platform.startswith("win"):
                    os.chmod(target, mode)

    return symlinks_map, modes_map


def _check_forbidden_relpath(rel_posix: str) -> None:
    low = f"/{rel_posix.lower()}"
    for forbidden in FORBIDDEN_ARCHIVE_PATTERNS:
        pattern = forbidden if forbidden.startswith("/") else f"/{forbidden}"
        if low.endswith(pattern) or pattern in low:
            raise RuntimeError(f"Forbidden file staged for release archive: {rel_posix}")


def create_deterministic_zip(source_dir: Path, zip_path: Path, *, root_prefix: str) -> Path:
    """Create a compressed ZIP archive with deterministic sorted entries."""
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_zip = zip_path.with_suffix(".zip.tmp")
    files = sorted(p for p in source_dir.rglob("*") if p.is_file())
    try:
        with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            for file_path in files:
                rel = file_path.relative_to(source_dir).as_posix()
                _check_forbidden_relpath(rel)
                zf.write(file_path, arcname=f"{root_prefix}/{rel}")
        tmp_zip.replace(zip_path)
    finally:
        if tmp_zip.exists():
            tmp_zip.unlink(missing_ok=True)
    return zip_path


def create_deterministic_tar_gz(
    source_dir: Path,
    tar_path: Path,
    *,
    root_prefix: str,
    symlinks_map: Optional[Mapping[str, str]] = None,
    modes_map: Optional[Mapping[str, int]] = None,
    executable_paths: Sequence[str] = ("tblight",),
) -> Path:
    """Create a deterministic `.tar.gz` preserving symlinks and Unix executable permissions."""
    tar_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_tar = Path(f"{tar_path}.tmp")
    extra_symlinks = dict(symlinks_map or {})
    recorded_modes = dict(modes_map or {})
    forced_exec = set(executable_paths)

    entries: dict[str, tuple[str, Optional[Path]]] = {}
    for path in source_dir.rglob("*"):
        rel = path.relative_to(source_dir).as_posix()
        if path.is_symlink():
            entries[rel] = ("symlink", path)
        elif path.is_file():
            entries[rel] = ("file", path)

    # Ensure symlinks that could not be materialized on unprivileged Windows are still emitted
    for rel_link in extra_symlinks:
        entries.setdefault(rel_link, ("symlink", None))

    try:
        with tarfile.open(tmp_tar, "w:gz", compresslevel=6) as tf:
            for rel in sorted(entries.keys()):
                _check_forbidden_relpath(rel)
                kind, path = entries[rel]
                arcname = f"{root_prefix}/{rel}"
                info = tarfile.TarInfo(name=arcname)
                info.uid = 0
                info.gid = 0
                info.uname = ""
                info.gname = ""

                if kind == "symlink":
                    linkname = os.readlink(path) if (path is not None and path.is_symlink()) else extra_symlinks[rel]
                    info.type = tarfile.SYMTYPE
                    info.linkname = linkname
                    info.mode = 0o777
                    info.size = 0
                    info.mtime = 0
                    tf.addfile(info)
                else:
                    assert path is not None
                    st = path.lstat()
                    info.type = tarfile.REGTYPE
                    info.size = st.st_size
                    info.mtime = int(st.st_mtime)
                    if rel in forced_exec:
                        info.mode = 0o755
                    elif rel in recorded_modes:
                        info.mode = recorded_modes[rel]
                    elif not sys.platform.startswith("win"):
                        info.mode = stat.S_IMODE(st.st_mode)
                    else:
                        info.mode = 0o644
                    with path.open("rb") as fh:
                        tf.addfile(info, fileobj=fh)
        tmp_tar.replace(tar_path)
    finally:
        if tmp_tar.exists():
            tmp_tar.unlink(missing_ok=True)
    return tar_path


def normalize_version_tag(version: str) -> str:
    clean = version.strip()
    if not clean:
        raise ValueError("Version string must be non-empty.")
    return clean if clean.startswith("v") else f"v{clean}"


def build_release(
    *,
    target: str,
    version: str,
    output_dir: Path,
    repo_root: Path = REPO_ROOT,
    frontend_dist: Optional[Path] = None,
    requirements_path: Optional[Path] = None,
    runtime_archive: Optional[Path] = None,
    runtime_url: Optional[str] = None,
    runtime_sha256: Optional[str] = None,
    skip_pip: bool = False,
) -> tuple[Path, Path]:
    """Assemble `tblight-<version>-<target>.(zip|tar.gz)` and its `.sha256` file."""
    if target not in TARGET_SPECS:
        raise ValueError(f"Unknown release target '{target}'. Supported: {', '.join(TARGET_SPECS)}")
    spec = TARGET_SPECS[target]

    tag = normalize_version_tag(version)
    dist_path = (repo_root / "frontend" / "dist") if frontend_dist is None else Path(frontend_dist)
    req_path = (repo_root / "requirements.txt") if requirements_path is None else Path(requirements_path)
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    root_prefix = f"tblight-{tag}-{spec.name}"
    archive_path = out_dir / f"{root_prefix}.{spec.archive_format}"

    expected_sha = spec.runtime_sha256 if runtime_sha256 is None else runtime_sha256
    download_url = spec.runtime_url if runtime_url is None else runtime_url

    if runtime_archive is not None:
        rt_path = Path(runtime_archive)
        verify_sha256(rt_path, expected_sha)
    else:
        cache_path = out_dir / spec.runtime_filename
        rt_path = download_verified_file(download_url, cache_path, expected_sha)

    with tempfile.TemporaryDirectory(prefix=f"tblight-stage-{spec.name}-") as tmp_dir:
        pkg_root = Path(tmp_dir) / root_prefix
        runtime_dir = pkg_root / "runtime"
        site_packages_dir = runtime_dir.joinpath(*spec.site_packages_relpath)

        symlinks_map: dict[str, str] = {}
        modes_map: dict[str, int] = {}

        if spec.runtime_kind == "windows-embed-zip":
            _extract_zip_safely(rt_path, runtime_dir)
            configure_windows_pth_file(runtime_dir)
        elif spec.runtime_kind == "pbs-tar-gz":
            raw_symlinks, raw_modes = _extract_tar_safely(rt_path, runtime_dir, strip_prefix="python")
            symlinks_map = {f"runtime/{k}": v for k, v in raw_symlinks.items()}
            modes_map = {f"runtime/{k}": v for k, v in raw_modes.items()}
            configure_posix_app_pth(site_packages_dir)
        else:
            raise ValueError(f"Unsupported runtime_kind: {spec.runtime_kind}")

        if not skip_pip:
            install_runtime_wheels(
                req_path,
                site_packages_dir,
                pip_platform=spec.pip_platform,
                python_minor=spec.python_minor,
            )

        stage_app_files(
            repo_root=repo_root,
            frontend_dist=dist_path,
            package_root=pkg_root,
            spec=spec,
        )

        if spec.archive_format == "zip":
            create_deterministic_zip(pkg_root, archive_path, root_prefix=root_prefix)
        elif spec.archive_format == "tar.gz":
            create_deterministic_tar_gz(
                pkg_root,
                archive_path,
                root_prefix=root_prefix,
                symlinks_map=symlinks_map,
                modes_map=modes_map,
                executable_paths=(spec.launcher_name,),
            )
        else:
            raise ValueError(f"Unsupported archive_format: {spec.archive_format}")

    sha_path = write_sha256_file(archive_path)
    return archive_path, sha_path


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


def isolated_smoke_env(
    base_env: Mapping[str, str],
    *,
    isolated_root: Path,
    hostile_pythonpath: Path,
    platform: Optional[str] = None,
) -> tuple[dict[str, str], Path]:
    """Build an isolated OS environment and expected default DB path for smoke tests."""
    plat = sys.platform if platform is None else platform
    env = dict(base_env)
    env["PYTHONPATH"] = str(hostile_pythonpath)
    env.pop("TB_DB_PATH", None)

    if plat.startswith("win"):
        local_appdata = isolated_root / "LocalAppData"
        local_appdata.mkdir(parents=True, exist_ok=True)
        env["LOCALAPPDATA"] = str(local_appdata)
        expected_db = local_appdata / "TourenbuchLight" / "TB6.sqlite"
    elif plat == "darwin":
        fake_home = isolated_root / "home"
        fake_home.mkdir(parents=True, exist_ok=True)
        env["HOME"] = str(fake_home)
        expected_db = fake_home / "Library" / "Application Support" / "TourenbuchLight" / "TB6.sqlite"
    else:
        xdg_data = isolated_root / "xdg_data"
        xdg_data.mkdir(parents=True, exist_ok=True)
        env["XDG_DATA_HOME"] = str(xdg_data)
        expected_db = xdg_data / "tourenbuch-light" / "TB6.sqlite"

    return env, expected_db


def smoke_test_release(archive_path: Path, *, timeout: float = 30.0) -> None:
    """Extract a built release archive (`.zip` or `.tar.gz`) and verify end-to-end behavior."""
    name_low = archive_path.name.lower()
    is_zip = name_low.endswith(".zip")
    is_targz = name_low.endswith(".tar.gz") or name_low.endswith(".tgz")
    if not (is_zip or is_targz):
        raise ValueError(f"Unsupported archive format for smoke test: {archive_path}")

    if is_zip and not sys.platform.startswith("win"):
        raise RuntimeError("Windows ZIP release smoke test must be executed on Windows.")
    if is_targz and sys.platform.startswith("win"):
        raise RuntimeError("POSIX .tar.gz release smoke test must be executed on Linux or macOS.")

    with tempfile.TemporaryDirectory(prefix="tblight-smoke-") as tmp:
        tmp_path = Path(tmp)
        extract_dir = tmp_path / "extracted"
        if is_zip:
            _extract_zip_safely(archive_path, extract_dir)
        else:
            _extract_tar_safely(archive_path, extract_dir)

        roots = [p for p in extract_dir.iterdir() if p.is_dir()]
        if len(roots) != 1:
            raise AssertionError(f"Expected single top-level directory in archive, found {roots}")
        pkg_root = roots[0]

        if is_zip:
            launcher = pkg_root / "tblight.cmd"
            assert launcher.is_file(), "tblight.cmd missing from archive"
            assert (pkg_root / "runtime" / "python.exe").is_file(), "runtime/python.exe missing"
            launcher_cmd = ["cmd", "/c", str(launcher)]
        else:
            launcher = pkg_root / "tblight"
            assert launcher.is_file(), "tblight launcher missing from archive"
            assert os.access(launcher, os.X_OK), "tblight launcher is not executable (0755)"
            assert (pkg_root / "runtime" / "bin" / "python3").exists(), "runtime/bin/python3 missing"
            launcher_cmd = [str(launcher)]

        assert not any(p.name.lower() == "tb6.sqlite" for p in pkg_root.rglob("*")), (
            "Archive must not contain a pre-created TB6.sqlite"
        )

        # Create a hostile PYTHONPATH with a sabotaged fastapi.py to prove strict isolation
        hostile_dir = tmp_path / "hostile_pythonpath"
        hostile_dir.mkdir()
        (hostile_dir / "fastapi.py").write_text(
            'raise RuntimeError("Host PYTHONPATH leaked into bundled runtime!")\n',
            encoding="utf-8",
        )

        env, expected_db = isolated_smoke_env(
            os.environ,
            isolated_root=tmp_path,
            hostile_pythonpath=hostile_dir,
        )

        # 1. Verify top-level and subcommand --help under isolated runtime
        for help_args in (["--help"], ["init", "--help"], ["bdb", "--help"], ["migrate", "--help"]):
            res = subprocess.run(
                [*launcher_cmd, *help_args],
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
            [*launcher_cmd, "serve", "--no-browser", "--port", str(port)],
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

            # Verify canonical 47-table DB was auto-created in isolated OS user-data directory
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
                [*launcher_cmd, "serve", "--no-browser", "--port", str(port)],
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
        prog="build_release.py",
        description="Assemble, verify binary wheels for, and smoke-test prebuilt Tourenbuch light releases.",
    )
    parser.add_argument(
        "--target",
        choices=sorted(TARGET_SPECS.keys()),
        default=None,
        help="Release target to build (default: auto-detect host OS/arch)",
    )
    parser.add_argument("--version", default="v0.0.0-dev", help="Release version tag (e.g. v1.2.0)")
    parser.add_argument(
        "--output-dir",
        default=str(REPO_ROOT / "release_build"),
        help="Output directory for the assembled archive and SHA-256 file",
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
        "--runtime-archive",
        default=None,
        help="Use a local Python runtime archive instead of downloading",
    )
    parser.add_argument(
        "--runtime-sha256",
        default=None,
        help="Override expected SHA-256 digest of the Python runtime archive",
    )
    parser.add_argument(
        "--check-wheels",
        action="store_true",
        help="Dry-run pip binary wheel resolution across all release targets (or --target) and exit",
    )
    parser.add_argument(
        "--smoke-test",
        action="store_true",
        help="Run the native end-to-end smoke test on the built archive after assembly",
    )
    parser.add_argument(
        "--smoke-test-archive",
        default=None,
        help="Run only the native end-to-end smoke test against an existing release archive",
    )
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.check_wheels:
        targets = [args.target] if args.target else list(TARGET_SPECS.keys())
        checked = check_target_wheels(Path(args.requirements), targets)
        print(f"Binary wheel check PASSED for targets: {', '.join(checked)}")
        return 0

    if args.smoke_test_archive:
        smoke_test_release(Path(args.smoke_test_archive))
        print(f"Smoke test PASSED: {args.smoke_test_archive}")
        return 0

    target = args.target or detect_host_target()
    archive_path, sha_path = build_release(
        target=target,
        version=args.version,
        output_dir=Path(args.output_dir),
        repo_root=REPO_ROOT,
        frontend_dist=Path(args.frontend_dist),
        requirements_path=Path(args.requirements),
        runtime_archive=Path(args.runtime_archive) if args.runtime_archive else None,
        runtime_sha256=args.runtime_sha256,
    )
    print(f"Built release archive: {archive_path}")
    print(f"Wrote SHA-256 file:    {sha_path}")

    if args.smoke_test:
        smoke_test_release(archive_path)
        print(f"Smoke test PASSED: {archive_path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
