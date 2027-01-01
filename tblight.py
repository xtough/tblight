"""
Tourenbuch light — Thin Top-Level CLI & Packaged Launcher

Double-clicking tblight.cmd (or running `tblight` / `tblight serve`) starts the
local FastAPI + SQLite server on 127.0.0.1:8000 and opens the default browser.
Subcommands dispatch to the standalone maintenance and Firebird 2.1 migration
tools via isolated subprocesses while keeping `app.py` strictly decoupled from
migration code.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time
from typing import Callable, Mapping, Optional
import urllib.error
import urllib.request
import webbrowser

APP_DIR = Path(__file__).resolve().parent
APP_TITLE = "Tourenbuch light"
APP_DATA_DIR_WIN_MAC = "TourenbuchLight"
APP_DATA_DIR_LINUX = "tourenbuch-light"
DB_FILENAME = "TB6.sqlite"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000

MAINTENANCE_SUBCOMMANDS: dict[str, tuple[str, str]] = {
    "init": ("init_db.py", "Initialize an empty canonical SQLite database (no Firebird required)"),
    "backup": ("backup_db.py", "Create atomic online SQLite backups or restore a backup"),
    "catalog": ("catalog_pkg.py", "Export, validate, or additively import .tblight catalog packages"),
    "bdb": ("bdb_klf.py", "Fetch, list, export, or import Brutscher DB catalogs (sandsteinklettern.de)"),
    "clean": ("clean_db.py", "Prune a migrated database to the 47 canonical runtime tables"),
}

MIGRATION_SUBCOMMANDS: dict[str, tuple[str, str]] = {
    "restore-fdb": ("fdb_restore.py", "Restore a Tourenbuch VI Firebird 2.1 backup (.fbk.zip) to .FDB"),
    "migrate": ("migrate_to_sqlite.py", "Migrate Firebird 2.1 database to SQLite (candidate -> validate -> promote)"),
    "validate": ("validate_migration_fidelity.py", "Run Firebird 2.1 vs. SQLite migration fidelity checks"),
}

DISPATCH_SUBCOMMANDS: dict[str, tuple[str, str]] = {
    **MAINTENANCE_SUBCOMMANDS,
    **MIGRATION_SUBCOMMANDS,
}


@dataclass(frozen=True)
class ResolvedDbPath:
    """Resolved SQLite database path with provenance metadata."""

    path: Path
    explicit: bool
    source: str  # "cli" | "env" | "portable" | "user-data" | "repo"


def is_packaged(env: Optional[Mapping[str, str]] = None) -> bool:
    """Return True when invoked from a prebuilt packaged launcher."""
    environ = os.environ if env is None else env
    return environ.get("TB_PACKAGED") == "1"


def os_user_data_dir(
    *,
    env: Optional[Mapping[str, str]] = None,
    platform: Optional[str] = None,
    home: Optional[Path] = None,
) -> Path:
    """Return the platform-appropriate writable user-data directory."""
    environ = os.environ if env is None else env
    plat = sys.platform if platform is None else platform
    home_dir = Path.home() if home is None else home

    if plat.startswith("win"):
        local_app_data = (environ.get("LOCALAPPDATA") or "").strip()
        if local_app_data:
            return Path(local_app_data) / APP_DATA_DIR_WIN_MAC
        return home_dir / "AppData" / "Local" / APP_DATA_DIR_WIN_MAC

    if plat == "darwin":
        return home_dir / "Library" / "Application Support" / APP_DATA_DIR_WIN_MAC

    xdg = (environ.get("XDG_DATA_HOME") or "").strip()
    if xdg:
        return Path(xdg) / APP_DATA_DIR_LINUX
    return home_dir / ".local" / "share" / APP_DATA_DIR_LINUX


def resolve_db_path(
    explicit_db: Optional[str] = None,
    *,
    env: Optional[Mapping[str, str]] = None,
    platform: Optional[str] = None,
    app_dir: Optional[Path] = None,
    home: Optional[Path] = None,
) -> ResolvedDbPath:
    """Resolve the SQLite database path with deterministic upgrade-safe precedence.

    Precedence:
      1. Explicit `--db` CLI argument
      2. Explicit `TB_DB_PATH` environment variable
      3. Portable `TB6.sqlite` existing next to launcher (`TB_LAUNCHER_DIR`) or repo root
      4. Default: OS user-data directory in packaged mode, or `<repo>/TB6.sqlite` in source checkouts
    """
    environ = os.environ if env is None else env
    root_dir = APP_DIR if app_dir is None else Path(app_dir)

    if explicit_db is not None and explicit_db.strip():
        return ResolvedDbPath(path=Path(explicit_db.strip()), explicit=True, source="cli")

    env_db = (environ.get("TB_DB_PATH") or "").strip()
    if env_db:
        return ResolvedDbPath(path=Path(env_db), explicit=True, source="env")

    launcher_raw = (environ.get("TB_LAUNCHER_DIR") or "").strip()
    portable_dir = Path(launcher_raw) if launcher_raw else root_dir
    portable_db = portable_dir / DB_FILENAME
    if portable_db.is_file():
        return ResolvedDbPath(path=portable_db, explicit=False, source="portable")

    if is_packaged(environ):
        user_db = os_user_data_dir(env=environ, platform=platform, home=home) / DB_FILENAME
        return ResolvedDbPath(path=user_db, explicit=False, source="user-data")

    return ResolvedDbPath(path=root_dir / DB_FILENAME, explicit=False, source="repo")


def ensure_serve_database(
    resolved: ResolvedDbPath,
    *,
    packaged: bool,
    app_dir: Optional[Path] = None,
) -> tuple[bool, Optional[str]]:
    """Ensure the database exists for `serve`, auto-initializing only on first packaged default run.

    Returns `(initialized_now, error_message)`.
    Never overwrites an existing database and never creates a missing database at an
    explicit `--db` / `TB_DB_PATH` override or in a non-packaged source checkout.
    """
    if resolved.path.is_file():
        return False, None

    if resolved.explicit:
        return False, (
            f"Database file not found at explicit path: {resolved.path}\n"
            f"Check --db / TB_DB_PATH, or initialize a new database with 'tblight init --db \"{resolved.path}\"'."
        )

    if not packaged:
        return False, (
            f"Database file not found: {resolved.path}\n"
            "Run 'py tblight.py init' (or 'py init_db.py') to create an empty database, "
            "restore a SQLite backup, or migrate a Tourenbuch VI backup."
        )

    root_dir = APP_DIR if app_dir is None else Path(app_dir)
    import init_db

    init_db.init_database(
        resolved.path,
        force=False,
        schema_path=root_dir / "schema" / "schema.sql",
        seed_path=root_dir / "schema" / "seed_reference.sql",
    )
    return True, None


def _probe_host(host: str) -> str:
    if host in ("0.0.0.0", "::", ""):
        return "127.0.0.1"
    return host


def is_port_in_use(host: str, port: int, *, timeout: float = 0.4) -> bool:
    """Return True if a TCP listener is already accepting connections on (host, port)."""
    target_host = _probe_host(host)
    try:
        with socket.create_connection((target_host, port), timeout=timeout):
            return True
    except OSError:
        return False


def is_tblight_instance(host: str, port: int, *, timeout: float = 5.0) -> bool:
    """Identify a running server, allowing time for lazy OpenAPI schema generation."""
    url = f"http://{_probe_host(host)}:{port}/openapi.json"
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if getattr(resp, "status", 200) != 200:
                return False
            payload = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, UnicodeDecodeError):
        return False

    info = payload.get("info") if isinstance(payload, dict) else None
    return isinstance(info, dict) and info.get("title") == APP_TITLE


def _wait_and_open_browser(
    is_ready: Callable[[], bool],
    stop_event: threading.Event,
    url: str,
    browser_opener: Callable[[str], object],
    *,
    timeout: float = 15.0,
    poll_interval: float = 0.05,
) -> None:
    deadline = time.monotonic() + timeout
    while not stop_event.is_set() and time.monotonic() < deadline:
        if is_ready():
            try:
                browser_opener(url)
            except Exception:
                pass
            return
        stop_event.wait(poll_interval)


def _run_uvicorn_with_browser(
    *,
    fastapi_app,
    host: str,
    port: int,
    url: str,
    open_browser: bool,
    browser_opener: Callable[[str], object],
) -> None:
    import uvicorn

    config = uvicorn.Config(fastapi_app, host=host, port=port, reload=False)
    server = uvicorn.Server(config)

    stop_event = threading.Event()
    watcher: Optional[threading.Thread] = None
    if open_browser:
        watcher = threading.Thread(
            target=_wait_and_open_browser,
            args=(lambda: bool(server.started), stop_event, url, browser_opener),
            daemon=True,
        )
        watcher.start()

    try:
        server.run()
    finally:
        stop_event.set()
        if watcher is not None:
            watcher.join(timeout=1.0)


def build_serve_parser(prog: str = "tblight serve") -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=prog,
        description="Start the Tourenbuch light local server and open the web UI in the default browser.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Database path precedence:\n"
            "  1. --db <path> or TB_DB_PATH environment variable\n"
            "  2. Existing TB6.sqlite next to the launcher (portable mode)\n"
            "  3. OS user-data directory in packaged releases:\n"
            "     - Windows: %LOCALAPPDATA%\\TourenbuchLight\\TB6.sqlite\n"
            "     - macOS:   ~/Library/Application Support/TourenbuchLight/TB6.sqlite\n"
            "     - Linux:   ~/.local/share/tourenbuch-light/TB6.sqlite (or $XDG_DATA_HOME)\n\n"
            "Examples:\n"
            "  tblight\n"
            "  tblight serve --port 8001\n"
            "  tblight serve --no-browser --db ./TB6_test.sqlite"
        ),
    )
    parser.add_argument("--host", default=DEFAULT_HOST, help=f"host address to bind (default: {DEFAULT_HOST})")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"port to listen on (default: {DEFAULT_PORT})")
    parser.add_argument("--db", default=None, help="explicit path to SQLite database (overrides TB_DB_PATH)")
    parser.add_argument("--no-browser", action="store_true", help="do not open the default web browser automatically")
    parser.add_argument(
        "--api-only",
        action="store_true",
        help="serve only /api without requiring a prebuilt web UI",
    )
    return parser


def run_serve(
    argv: list[str],
    *,
    env: Optional[Mapping[str, str]] = None,
    platform: Optional[str] = None,
    app_dir: Optional[Path] = None,
    browser_opener: Callable[[str], object] = webbrowser.open,
    port_probe: Callable[[str, int], bool] = is_port_in_use,
    instance_probe: Callable[[str, int], bool] = is_tblight_instance,
    server_runner: Optional[Callable[..., None]] = None,
) -> int:
    parser = build_serve_parser()
    args = parser.parse_args(argv)

    if args.port < 1 or args.port > 65535:
        print(f"ERROR: Invalid port {args.port}. Port must be between 1 and 65535.", file=sys.stderr)
        return 1

    environ = os.environ if env is None else env
    root_dir = APP_DIR if app_dir is None else Path(app_dir)
    packaged = is_packaged(environ)
    url = f"http://{_probe_host(args.host)}:{args.port}"

    if port_probe(args.host, args.port):
        if instance_probe(args.host, args.port):
            print(f"{APP_TITLE} is already running at {url}")
            if not args.no_browser:
                browser_opener(url)
            return 0
        next_port = args.port + 1 if args.port < 65535 else 8001
        cmd_hint = "tblight.cmd" if (platform or sys.platform).startswith("win") else "./tblight"
        print(
            f"ERROR: Port {args.port} on {args.host} is already in use by another program.\n"
            f"Close the conflicting program or start on another port:\n"
            f"  {cmd_hint} serve --port {next_port}",
            file=sys.stderr,
        )
        return 1

    resolved = resolve_db_path(args.db, env=environ, platform=platform, app_dir=root_dir)
    try:
        initialized, db_err = ensure_serve_database(resolved, packaged=packaged, app_dir=root_dir)
    except Exception as exc:
        print(f"ERROR: Failed to initialize database at {resolved.path}: {exc}", file=sys.stderr)
        return 1

    if db_err:
        print(f"ERROR: {db_err}", file=sys.stderr)
        return 1

    if initialized:
        print(f"Initialized new canonical database: {resolved.path}")

    import app as backend

    backend.app.state.db_path = resolved.path
    backend.app.state._integrity_cache = {}
    backend.app.state.frontend_dist = root_dir / "frontend" / "dist"

    if not args.api_only:
        problem = backend.frontend_build_problem(backend.get_frontend_dist())
        if problem:
            print(f"ERROR: {problem}", file=sys.stderr)
            return 1

    print(f"{APP_TITLE}")
    print(f"  Database: {resolved.path}")
    print(f"  Web UI:   {url}")
    print("Keep this window open while using the app. Press Ctrl+C or close this window to stop.")

    runner = _run_uvicorn_with_browser if server_runner is None else server_runner
    try:
        runner(
            fastapi_app=backend.app,
            host=args.host,
            port=args.port,
            url=url,
            open_browser=not args.no_browser,
            browser_opener=browser_opener,
        )
    except KeyboardInterrupt:
        pass
    return 0


def _has_flag(argv: list[str], *flags: str) -> bool:
    for arg in argv:
        for flag in flags:
            if arg == flag or arg.startswith(f"{flag}="):
                return True
    return False


def _resolve_relative_tbbackup_args(argv: list[str], cwd: Path) -> list[str]:
    """Resolve relative --tbbackup paths against the caller's cwd if present there."""
    out: list[str] = []
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--tbbackup" and i + 1 < len(argv):
            raw = argv[i + 1]
            candidate = Path(raw)
            if not candidate.is_absolute() and (cwd / candidate).exists():
                out.extend(["--tbbackup", str((cwd / candidate).resolve())])
            else:
                out.extend([arg, raw])
            i += 2
            continue
        if arg.startswith("--tbbackup="):
            raw = arg.split("=", 1)[1]
            candidate = Path(raw)
            if not candidate.is_absolute() and (cwd / candidate).exists():
                out.append(f"--tbbackup={(cwd / candidate).resolve()}")
            else:
                out.append(arg)
            i += 1
            continue
        out.append(arg)
        i += 1
    return out


def prepare_subcommand_invocation(
    subcommand: str,
    argv: list[str],
    *,
    env: Optional[Mapping[str, str]] = None,
    platform: Optional[str] = None,
    app_dir: Optional[Path] = None,
    cwd: Optional[Path] = None,
) -> tuple[list[str], dict[str, str], Optional[Path]]:
    """Build `(command, child_env, ensure_dir)` for an isolated subprocess subcommand."""
    environ = os.environ if env is None else env
    root_dir = APP_DIR if app_dir is None else Path(app_dir)
    caller_cwd = Path.cwd() if cwd is None else Path(cwd)
    script_name, _ = DISPATCH_SUBCOMMANDS[subcommand]
    script_path = root_dir / script_name

    child_env = dict(environ)
    forwarded = list(argv)
    ensure_dir: Optional[Path] = None
    is_help = _has_flag(forwarded, "-h", "--help")

    resolved = resolve_db_path(None, env=environ, platform=platform, app_dir=root_dir)

    if subcommand in MAINTENANCE_SUBCOMMANDS:
        if not child_env.get("TB_DB_PATH"):
            child_env["TB_DB_PATH"] = str(resolved.path)
    elif subcommand == "migrate" and not is_help:
        forwarded = _resolve_relative_tbbackup_args(forwarded, caller_cwd)
        if not _has_flag(forwarded, "--tbbackup") and not child_env.get("TBBACKUP"):
            cwd_fdb = caller_cwd / "TB6DATENBANK.FDB"
            if cwd_fdb.is_file():
                forwarded.extend(["--tbbackup", str(cwd_fdb.resolve())])
        if not _has_flag(forwarded, "--accepted-db"):
            forwarded.extend(["--accepted-db", str(resolved.path)])
            ensure_dir = resolved.path.parent
        if not _has_flag(forwarded, "--candidate-db"):
            forwarded.extend(["--candidate-db", f"{resolved.path}.candidate"])
            ensure_dir = resolved.path.parent
        if not child_env.get("TB_REPORT_DIR"):
            child_env["TB_REPORT_DIR"] = str(resolved.path.parent / "validation_reports")
    elif subcommand == "validate" and not is_help:
        forwarded = _resolve_relative_tbbackup_args(forwarded, caller_cwd)
        if not _has_flag(forwarded, "--tbbackup") and not child_env.get("TBBACKUP"):
            cwd_fdb = caller_cwd / "TB6DATENBANK.FDB"
            if cwd_fdb.is_file():
                forwarded.extend(["--tbbackup", str(cwd_fdb.resolve())])
        if not _has_flag(forwarded, "--target-db"):
            forwarded.extend(["--target-db", str(resolved.path)])
        if not _has_flag(forwarded, "--accepted-db"):
            forwarded.extend(["--accepted-db", str(resolved.path)])
        if not _has_flag(forwarded, "--report-dir") and not child_env.get("TB_REPORT_DIR"):
            child_env["TB_REPORT_DIR"] = str(resolved.path.parent / "validation_reports")

    plat = sys.platform if platform is None else platform
    packaged = is_packaged(environ)
    if packaged:
        child_env.pop("PYTHONPATH", None)

    py_flags = ["-I"] if (packaged and not plat.startswith("win")) else []
    command = [sys.executable, *py_flags, str(script_path), *forwarded]
    return command, child_env, ensure_dir


def dispatch_subcommand(
    subcommand: str,
    argv: list[str],
    *,
    env: Optional[Mapping[str, str]] = None,
    platform: Optional[str] = None,
    app_dir: Optional[Path] = None,
    cwd: Optional[Path] = None,
    runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
) -> int:
    command, child_env, ensure_dir = prepare_subcommand_invocation(
        subcommand,
        argv,
        env=env,
        platform=platform,
        app_dir=app_dir,
        cwd=cwd,
    )
    if ensure_dir is not None:
        ensure_dir.mkdir(parents=True, exist_ok=True)
    result = runner(command, env=child_env, check=False)
    return int(result.returncode)


def format_top_level_help() -> str:
    lines = [
        "usage: tblight [command] [options]",
        "",
        "Tourenbuch light - SQLite climbing logbook server and CLI tools.",
        "",
        "Running without a command starts the local server on http://127.0.0.1:8000",
        "and opens your default web browser (equivalent to `tblight serve`).",
        "",
        "Commands:",
        "  serve        Start the web backend and open the web UI (default)",
    ]
    for name, (_, desc) in MAINTENANCE_SUBCOMMANDS.items():
        lines.append(f"  {name:<12} {desc}")
    lines.append("")
    lines.append("Tourenbuch VI Migration Commands (require Firebird 2.1):")
    for name, (_, desc) in MIGRATION_SUBCOMMANDS.items():
        lines.append(f"  {name:<12} {desc}")
    lines.extend(
        [
            "",
            "Database Path Resolution:",
            "  1. --db <path> or TB_DB_PATH environment variable",
            "  2. Existing TB6.sqlite next to the launcher (portable override)",
            "  3. Packaged default (OS user-data directory):",
            "     - Windows: %LOCALAPPDATA%\\TourenbuchLight\\TB6.sqlite",
            "     - macOS:   ~/Library/Application Support/TourenbuchLight/TB6.sqlite",
            "     - Linux:   ~/.local/share/tourenbuch-light/TB6.sqlite (or $XDG_DATA_HOME)",
            "",
            "Run `tblight <command> --help` for command-specific options.",
        ]
    )
    return "\n".join(lines)


def main(
    argv: Optional[list[str]] = None,
    *,
    env: Optional[Mapping[str, str]] = None,
    platform: Optional[str] = None,
    app_dir: Optional[Path] = None,
    cwd: Optional[Path] = None,
    browser_opener: Callable[[str], object] = webbrowser.open,
    port_probe: Callable[[str, int], bool] = is_port_in_use,
    instance_probe: Callable[[str, int], bool] = is_tblight_instance,
    server_runner: Optional[Callable[..., None]] = None,
    subcommand_runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
) -> int:
    args = list(sys.argv[1:] if argv is None else argv)

    if not args:
        return run_serve(
            [],
            env=env,
            platform=platform,
            app_dir=app_dir,
            browser_opener=browser_opener,
            port_probe=port_probe,
            instance_probe=instance_probe,
            server_runner=server_runner,
        )

    first = args[0]
    if first in ("-h", "--help"):
        print(format_top_level_help())
        return 0

    if first == "serve":
        return run_serve(
            args[1:],
            env=env,
            platform=platform,
            app_dir=app_dir,
            browser_opener=browser_opener,
            port_probe=port_probe,
            instance_probe=instance_probe,
            server_runner=server_runner,
        )

    if first in DISPATCH_SUBCOMMANDS:
        return dispatch_subcommand(
            first,
            args[1:],
            env=env,
            platform=platform,
            app_dir=app_dir,
            cwd=cwd,
            runner=subcommand_runner,
        )

    if first.startswith("-"):
        return run_serve(
            args,
            env=env,
            platform=platform,
            app_dir=app_dir,
            browser_opener=browser_opener,
            port_probe=port_probe,
            instance_probe=instance_probe,
            server_runner=server_runner,
        )

    print(f"ERROR: Unknown command '{first}'.\n", file=sys.stderr)
    print(format_top_level_help(), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
