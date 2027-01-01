"""Isolated unit tests for the thin top-level CLI and packaged launcher (tblight.py)."""

from __future__ import annotations

import ast
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import sqlite3
import subprocess
import threading
import time

import pytest

import tblight


REPO_ROOT = Path(__file__).resolve().parent


# ── Task 2.1: Upgrade-Safe Database Path Resolution & First-Run Bootstrap ────


def test_resolve_db_path_precedence_windows(tmp_path: Path):
    launcher_dir = tmp_path / "release_folder"
    launcher_dir.mkdir()
    local_app = tmp_path / "LocalAppData"
    portable_db = launcher_dir / "TB6.sqlite"
    env_db = tmp_path / "env.sqlite"
    cli_db = tmp_path / "cli.sqlite"

    base_env = {
        "TB_PACKAGED": "1",
        "TB_LAUNCHER_DIR": str(launcher_dir),
        "LOCALAPPDATA": str(local_app),
    }

    # 4. Packaged default -> %LOCALAPPDATA%\TourenbuchLight\TB6.sqlite
    res = tblight.resolve_db_path(None, env=base_env, platform="win32", app_dir=launcher_dir / "app")
    assert res.path == local_app / "TourenbuchLight" / "TB6.sqlite"
    assert res.explicit is False
    assert res.source == "user-data"

    # 3. Portable TB6.sqlite next to launcher overrides OS user-data default
    portable_db.write_bytes(b"SQLite format 3\x00")
    res = tblight.resolve_db_path(None, env=base_env, platform="win32", app_dir=launcher_dir / "app")
    assert res.path == portable_db
    assert res.explicit is False
    assert res.source == "portable"

    # 2. TB_DB_PATH overrides portable TB6.sqlite
    env_with_db = {**base_env, "TB_DB_PATH": str(env_db)}
    res = tblight.resolve_db_path(None, env=env_with_db, platform="win32", app_dir=launcher_dir / "app")
    assert res.path == env_db
    assert res.explicit is True
    assert res.source == "env"

    # 1. --db overrides TB_DB_PATH and portable
    res = tblight.resolve_db_path(str(cli_db), env=env_with_db, platform="win32", app_dir=launcher_dir / "app")
    assert res.path == cli_db
    assert res.explicit is True
    assert res.source == "cli"


def test_resolve_db_path_platforms_and_source_checkout(tmp_path: Path):
    fake_home = tmp_path / "home"
    app_dir = tmp_path / "repo"
    app_dir.mkdir()

    # Source checkout (not packaged, no local TB6.sqlite) -> <repo>/TB6.sqlite
    res_src = tblight.resolve_db_path(None, env={}, platform="win32", app_dir=app_dir, home=fake_home)
    assert res_src.path == app_dir / "TB6.sqlite"
    assert res_src.explicit is False
    assert res_src.source == "repo"

    # Windows fallback when LOCALAPPDATA unset
    res_win = tblight.resolve_db_path(
        None,
        env={"TB_PACKAGED": "1", "TB_LAUNCHER_DIR": str(tmp_path / "pkg")},
        platform="win32",
        app_dir=app_dir,
        home=fake_home,
    )
    assert res_win.path == fake_home / "AppData" / "Local" / "TourenbuchLight" / "TB6.sqlite"

    # macOS packaged default
    res_mac = tblight.resolve_db_path(
        None,
        env={"TB_PACKAGED": "1", "TB_LAUNCHER_DIR": str(tmp_path / "pkg")},
        platform="darwin",
        app_dir=app_dir,
        home=fake_home,
    )
    assert res_mac.path == fake_home / "Library" / "Application Support" / "TourenbuchLight" / "TB6.sqlite"

    # Linux packaged default (XDG unset vs set)
    res_linux = tblight.resolve_db_path(
        None,
        env={"TB_PACKAGED": "1", "TB_LAUNCHER_DIR": str(tmp_path / "pkg")},
        platform="linux",
        app_dir=app_dir,
        home=fake_home,
    )
    assert res_linux.path == fake_home / ".local" / "share" / "tourenbuch-light" / "TB6.sqlite"

    xdg_dir = tmp_path / "xdg_data"
    res_xdg = tblight.resolve_db_path(
        None,
        env={"TB_PACKAGED": "1", "TB_LAUNCHER_DIR": str(tmp_path / "pkg"), "XDG_DATA_HOME": str(xdg_dir)},
        platform="linux",
        app_dir=app_dir,
        home=fake_home,
    )
    assert res_xdg.path == xdg_dir / "tourenbuch-light" / "TB6.sqlite"


def test_ensure_serve_database_auto_inits_packaged_default_only(tmp_path: Path):
    target_db = tmp_path / "LocalAppData" / "TourenbuchLight" / "TB6.sqlite"
    resolved = tblight.ResolvedDbPath(path=target_db, explicit=False, source="user-data")

    initialized, err = tblight.ensure_serve_database(resolved, packaged=True, app_dir=REPO_ROOT)
    assert err is None
    assert initialized is True
    assert target_db.is_file()

    # Verify it is a valid canonical 47-table SQLite database with pre-seeded lookups
    con = sqlite3.connect(target_db)
    try:
        tables = {
            r[0]
            for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
        }
        assert len(tables) == 47
        assert con.execute('SELECT COUNT(*) FROM "GRADE"').fetchone()[0] > 0
        assert con.execute('SELECT COUNT(*) FROM "BEGEHUNGEN"').fetchone()[0] == 0
    finally:
        con.close()

    # Calling again leaves existing file intact without overwriting
    mtime_before = target_db.stat().st_mtime_ns
    initialized_again, err_again = tblight.ensure_serve_database(resolved, packaged=True, app_dir=REPO_ROOT)
    assert err_again is None
    assert initialized_again is False
    assert target_db.stat().st_mtime_ns == mtime_before


def test_ensure_serve_database_refuses_explicit_or_unpackaged_missing(tmp_path: Path):
    missing_explicit = tmp_path / "typo.sqlite"
    resolved_explicit = tblight.ResolvedDbPath(path=missing_explicit, explicit=True, source="cli")
    init_flag, err = tblight.ensure_serve_database(resolved_explicit, packaged=True, app_dir=REPO_ROOT)
    assert init_flag is False
    assert err is not None and str(missing_explicit) in err
    assert not missing_explicit.exists()

    missing_repo = tmp_path / "repo_missing.sqlite"
    resolved_repo = tblight.ResolvedDbPath(path=missing_repo, explicit=False, source="repo")
    init_flag, err = tblight.ensure_serve_database(resolved_repo, packaged=False, app_dir=REPO_ROOT)
    assert init_flag is False
    assert err is not None and "init" in err
    assert not missing_repo.exists()


# ── Task 2.2: Serve Startup, Browser Launch & Running-Instance Detection ─────


def _start_test_http_server(openapi_payload: dict | None, status_code: int = 200, *, delay: float = 0.0):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/openapi.json" and openapi_payload is not None:
                time.sleep(delay)
                body = json.dumps(openapi_payload).encode("utf-8")
                self.send_response(status_code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            else:
                self.send_response(404)
                self.end_headers()

        def log_message(self, format, *args):
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, httpd.server_address[1]


def test_serve_detects_instance_with_slow_cold_openapi_response(tmp_path: Path, capsys):
    httpd, port = _start_test_http_server({"info": {"title": "Tourenbuch light"}}, delay=1.25)
    started: list[dict] = []
    try:
        rc = tblight.main(
            ["serve", "--port", str(port), "--no-browser"],
            env={"TB_PACKAGED": "1", "LOCALAPPDATA": str(tmp_path)},
            platform="win32",
            app_dir=REPO_ROOT,
            server_runner=lambda **kw: started.append(kw),
        )
        assert rc == 0, capsys.readouterr().err
        assert started == []
        assert "already running" in capsys.readouterr().out
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_serve_detects_running_tblight_instance_and_opens_browser(tmp_path: Path, capsys):
    httpd, port = _start_test_http_server({"openapi": "3.1.0", "info": {"title": "Tourenbuch light"}})
    opened: list[str] = []
    started: list[dict] = []
    try:
        rc = tblight.main(
            ["serve", "--port", str(port)],
            env={"TB_PACKAGED": "1", "LOCALAPPDATA": str(tmp_path)},
            platform="win32",
            app_dir=REPO_ROOT,
            browser_opener=opened.append,
            server_runner=lambda **kw: started.append(kw),
        )
        assert rc == 0
        assert started == []
        assert opened == [f"http://127.0.0.1:{port}"]
        assert "already running" in capsys.readouterr().out

        # --no-browser suppresses opening when already running
        opened.clear()
        rc_quiet = tblight.main(
            ["serve", "--port", str(port), "--no-browser"],
            env={"TB_PACKAGED": "1", "LOCALAPPDATA": str(tmp_path)},
            platform="win32",
            app_dir=REPO_ROOT,
            browser_opener=opened.append,
            server_runner=lambda **kw: started.append(kw),
        )
        assert rc_quiet == 0
        assert opened == []
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_serve_reports_actionable_error_when_unrelated_process_owns_port(tmp_path: Path, capsys):
    httpd, port = _start_test_http_server({"info": {"title": "Some Other App"}})
    opened: list[str] = []
    started: list[dict] = []
    try:
        rc = tblight.main(
            ["serve", "--port", str(port)],
            env={"TB_PACKAGED": "1", "LOCALAPPDATA": str(tmp_path)},
            platform="win32",
            app_dir=REPO_ROOT,
            browser_opener=opened.append,
            server_runner=lambda **kw: started.append(kw),
        )
        assert rc == 1
        assert started == []
        assert opened == []
        err = capsys.readouterr().err
        assert f"Port {port}" in err
        assert "tblight.cmd serve --port" in err

        # On POSIX (Linux/macOS), port conflict hint recommends ./tblight serve --port <n>
        rc_posix = tblight.main(
            ["serve", "--port", str(port)],
            env={"TB_PACKAGED": "1", "XDG_DATA_HOME": str(tmp_path)},
            platform="linux",
            app_dir=REPO_ROOT,
            browser_opener=opened.append,
            server_runner=lambda **kw: started.append(kw),
        )
        assert rc_posix == 1
        err_posix = capsys.readouterr().err
        assert "./tblight serve --port" in err_posix
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_serve_defaults_bootstrap_and_flags(tmp_path: Path, capsys):
    pkg_dir = tmp_path / "pkg"
    app_dir = pkg_dir / "app"
    (app_dir / "schema").mkdir(parents=True)
    (app_dir / "schema" / "schema.sql").write_text(
        (REPO_ROOT / "schema" / "schema.sql").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    (app_dir / "schema" / "seed_reference.sql").write_text(
        (REPO_ROOT / "schema" / "seed_reference.sql").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    (app_dir / "frontend" / "dist").mkdir(parents=True)
    (app_dir / "frontend" / "dist" / "index.html").write_text("<!doctype html>", encoding="utf-8")

    local_app = tmp_path / "LocalAppData"
    env = {
        "TB_PACKAGED": "1",
        "TB_LAUNCHER_DIR": str(pkg_dir),
        "LOCALAPPDATA": str(local_app),
    }

    runs: list[dict] = []
    rc = tblight.main(
        [],
        env=env,
        platform="win32",
        app_dir=app_dir,
        port_probe=lambda h, p: False,
        server_runner=lambda **kw: runs.append(kw),
    )
    assert rc == 0
    assert len(runs) == 1
    assert runs[0]["host"] == "127.0.0.1"
    assert runs[0]["port"] == 8000
    assert runs[0]["url"] == "http://127.0.0.1:8000"
    assert runs[0]["open_browser"] is True
    expected_db = local_app / "TourenbuchLight" / "TB6.sqlite"
    assert expected_db.is_file()
    out = capsys.readouterr().out
    assert str(expected_db) in out
    assert "http://127.0.0.1:8000" in out

    # Override port and suppress browser
    runs.clear()
    rc2 = tblight.main(
        ["serve", "--port", "8123", "--no-browser"],
        env=env,
        platform="win32",
        app_dir=app_dir,
        port_probe=lambda h, p: False,
        server_runner=lambda **kw: runs.append(kw),
    )
    assert rc2 == 0
    assert runs[0]["port"] == 8123
    assert runs[0]["open_browser"] is False


def test_wait_and_open_browser_waits_for_readiness():
    opened: list[str] = []
    ready_state = {"ready": False}
    stop_event = threading.Event()

    def flip_ready():
        ready_state["ready"] = True

    timer = threading.Timer(0.05, flip_ready)
    timer.start()
    try:
        tblight._wait_and_open_browser(
            lambda: ready_state["ready"],
            stop_event,
            "http://127.0.0.1:8000",
            opened.append,
            timeout=2.0,
            poll_interval=0.01,
        )
    finally:
        timer.cancel()
    assert opened == ["http://127.0.0.1:8000"]

    # Stops cleanly without opening when cancelled before ready
    opened.clear()
    stop_now = threading.Event()
    stop_now.set()
    tblight._wait_and_open_browser(
        lambda: False,
        stop_now,
        "http://127.0.0.1:8000",
        opened.append,
        timeout=1.0,
        poll_interval=0.01,
    )
    assert opened == []


# ── Task 2.3: Thin Subcommand Dispatch, Help & Strict Decoupling ─────────────


def test_top_level_and_serve_help_and_unknown_command(capsys):
    assert tblight.main(["--help"]) == 0
    out = capsys.readouterr().out
    for cmd in ("serve", "init", "backup", "catalog", "bdb", "clean", "restore-fdb", "migrate", "validate"):
        assert cmd in out
    assert "Firebird 2.1" in out
    assert "TourenbuchLight" in out
    assert "Library/Application Support/TourenbuchLight" in out
    assert ".local/share/tourenbuch-light" in out

    with pytest.raises(SystemExit) as exc:
        tblight.main(["serve", "--help"])
    assert exc.value.code == 0
    serve_out = capsys.readouterr().out
    assert "--no-browser" in serve_out
    assert "--port" in serve_out
    assert "Library/Application Support/TourenbuchLight" in serve_out
    assert ".local/share/tourenbuch-light" in serve_out

    assert tblight.main(["does-not-exist"]) == 2
    assert "Unknown command" in capsys.readouterr().err


def test_maintenance_subcommands_inherit_resolved_db_and_return_exit_code(tmp_path: Path):
    local_app = tmp_path / "LocalAppData"
    pkg_dir = tmp_path / "pkg"
    pkg_dir.mkdir()
    env = {"TB_PACKAGED": "1", "TB_LAUNCHER_DIR": str(pkg_dir), "LOCALAPPDATA": str(local_app)}

    recorded: list[tuple[list[str], dict[str, str]]] = []

    def fake_runner(cmd, *, env, check):
        recorded.append((cmd, env))
        return subprocess.CompletedProcess(cmd, returncode=7)

    rc = tblight.main(
        ["backup", "backup", "--output", "out.sqlite.zip"],
        env=env,
        platform="win32",
        app_dir=REPO_ROOT,
        subcommand_runner=fake_runner,
    )
    assert rc == 7
    cmd, child_env = recorded[0]
    assert cmd[1] == str(REPO_ROOT / "backup_db.py")
    assert cmd[2:] == ["backup", "--output", "out.sqlite.zip"]
    assert child_env["TB_DB_PATH"] == str(local_app / "TourenbuchLight" / "TB6.sqlite")

    recorded.clear()
    assert tblight.main(["bdb", "import", "--region", "19", "--dry-run"], env=env,
                        platform="win32", app_dir=REPO_ROOT, subcommand_runner=fake_runner) == 7
    cmd, child_env = recorded[0]
    assert cmd[1] == str(REPO_ROOT / "bdb_klf.py")
    assert child_env["TB_DB_PATH"] == str(local_app / "TourenbuchLight" / "TB6.sqlite")


def test_packaged_posix_subcommand_enforces_isolated_flag_and_strips_pythonpath(tmp_path: Path):
    pkg_dir = tmp_path / "pkg"
    pkg_dir.mkdir()
    xdg = tmp_path / "xdg"

    for plat in ("linux", "darwin"):
        env = {
            "TB_PACKAGED": "1",
            "TB_LAUNCHER_DIR": str(pkg_dir),
            "XDG_DATA_HOME": str(xdg),
            "PYTHONPATH": "/hostile/site-packages",
        }
        cmd, child_env, _ = tblight.prepare_subcommand_invocation(
            "init",
            ["--help"],
            env=env,
            platform=plat,
            app_dir=REPO_ROOT,
        )
        assert cmd[1] == "-I"
        assert cmd[2] == str(REPO_ROOT / "init_db.py")
        assert cmd[3:] == ["--help"]
        assert "PYTHONPATH" not in child_env

    # Unpackaged source checkout on POSIX does NOT force -I or strip developer PYTHONPATH
    cmd_dev, env_dev, _ = tblight.prepare_subcommand_invocation(
        "init",
        ["--help"],
        env={"PYTHONPATH": "/dev/extra"},
        platform="linux",
        app_dir=REPO_ROOT,
    )
    assert cmd_dev[1] == str(REPO_ROOT / "init_db.py")
    assert env_dev["PYTHONPATH"] == "/dev/extra"


def test_migration_subcommands_forward_paths_report_dir_and_cwd_tbbackup(tmp_path: Path):
    local_app = tmp_path / "LocalAppData"
    pkg_dir = tmp_path / "pkg"
    pkg_dir.mkdir()
    caller_cwd = tmp_path / "user_workdir"
    caller_cwd.mkdir()
    fdb_file = caller_cwd / "TB6DATENBANK.FDB"
    fdb_file.write_bytes(b"fake-fdb")

    env = {"TB_PACKAGED": "1", "TB_LAUNCHER_DIR": str(pkg_dir), "LOCALAPPDATA": str(local_app)}
    expected_db = local_app / "TourenbuchLight" / "TB6.sqlite"

    recorded: list[tuple[list[str], dict[str, str]]] = []

    def fake_runner(cmd, *, env, check):
        recorded.append((cmd, env))
        return subprocess.CompletedProcess(cmd, returncode=0)

    # migrate auto-discovers relative --tbbackup from caller cwd and defaults accepted/candidate/report-dir
    rc = tblight.main(
        ["migrate", "--tbbackup", "TB6DATENBANK.FDB"],
        env=env,
        platform="win32",
        app_dir=REPO_ROOT,
        cwd=caller_cwd,
        subcommand_runner=fake_runner,
    )
    assert rc == 0
    cmd, child_env = recorded[-1]
    assert cmd[1] == str(REPO_ROOT / "migrate_to_sqlite.py")
    assert "--tbbackup" in cmd and str(fdb_file.resolve()) in cmd
    assert "--accepted-db" in cmd and str(expected_db) in cmd
    assert "--candidate-db" in cmd and f"{expected_db}.candidate" in cmd
    assert child_env["TB_REPORT_DIR"] == str(expected_db.parent / "validation_reports")
    assert expected_db.parent.is_dir()

    # --help does NOT inject extra DB flags
    rc_help = tblight.main(
        ["migrate", "--help"],
        env=env,
        platform="win32",
        app_dir=REPO_ROOT,
        cwd=caller_cwd,
        subcommand_runner=fake_runner,
    )
    assert rc_help == 0
    cmd_help, _ = recorded[-1]
    assert cmd_help[2:] == ["--help"]

    # validate sets --target-db, --accepted-db, and TB_REPORT_DIR
    rc_val = tblight.main(
        ["validate"],
        env=env,
        platform="win32",
        app_dir=REPO_ROOT,
        cwd=caller_cwd,
        subcommand_runner=fake_runner,
    )
    assert rc_val == 0
    cmd_val, child_env_val = recorded[-1]
    assert cmd_val[1] == str(REPO_ROOT / "validate_migration_fidelity.py")
    assert "--target-db" in cmd_val and str(expected_db) in cmd_val
    assert "--accepted-db" in cmd_val
    assert child_env_val["TB_REPORT_DIR"] == str(expected_db.parent / "validation_reports")

    # restore-fdb dispatches directly without modifying args
    rc_fdb = tblight.main(
        ["restore-fdb", "backup.fbk.zip"],
        env=env,
        platform="win32",
        app_dir=REPO_ROOT,
        cwd=caller_cwd,
        subcommand_runner=fake_runner,
    )
    assert rc_fdb == 0
    cmd_fdb, _ = recorded[-1]
    assert cmd_fdb[1] == str(REPO_ROOT / "fdb_restore.py")
    assert cmd_fdb[2:] == ["backup.fbk.zip"]


def test_app_and_tblight_remain_strictly_decoupled_from_migration_modules():
    forbidden = {"migrate_to_sqlite", "fdb_restore", "validate_migration_fidelity"}
    for filename in ("app.py", "tblight.py"):
        tree = ast.parse((REPO_ROOT / filename).read_text(encoding="utf-8"), filename=filename)
        imported: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
        assert imported.isdisjoint(forbidden), f"{filename} unexpectedly imports {imported & forbidden}"


# ── Task 2.4: Windows Launcher Script ────────────────────────────────────────


def test_windows_launcher_cmd_contract():
    launcher = REPO_ROOT / "packaging" / "windows" / "tblight.cmd"
    assert launcher.is_file()
    content = launcher.read_text(encoding="utf-8")
    assert 'set "TB_LAUNCHER_DIR=%~dp0"' in content
    assert 'set "TB_PACKAGED=1"' in content
    assert '"%~dp0runtime\\python.exe" "%~dp0app\\tblight.py" %*' in content
    assert 'if "%~1"=="" if not "%TB_EXIT%"=="0"' in content
    assert "pause" in content
    assert "exit /b %TB_EXIT%" in content
