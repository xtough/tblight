"""Offline fixtures and end-to-end checks for the Brutscher DB connector."""

import io
import json
import urllib.error
from pathlib import Path

import pytest

import bdb_klf as bdb


def dump_bytes(regions=2):
    return ("$GEBIET:\nGEBIETID\tGEBIET\tLAND\n" +
            "".join(f"{n}\tRegion_{n}\tDeutschland\n" for n in range(1, regions + 1)) +
            "$TEILGEBIET:\nGEBIETID\tSEKTORID\tSEKTORNAME_D\n" +
            "$GIPFEL:\nSEKTORID\tGIPFELID\tGIPFELNAME_D\n" +
            "$WEGE:\nGIPFELID\tWEGID\tWEGNAME_D\n").encode("cp1252")


class Response(io.BytesIO):
    status = 200
    headers = {"ETag": '"v1"', "Last-Modified": "Fri, 01 Jan 2027 00:00:05 GMT"}


def test_fetch_conditional_304_and_partial_protection(tmp_path, monkeypatch):
    requests = []
    def get(request, timeout):
        requests.append(request)
        return Response(dump_bytes())
    monkeypatch.setattr(bdb.urllib.request, "urlopen", get)
    result = bdb.fetch_klf(tmp_path)
    target = Path(result["path"])
    assert result["counts"]["GEBIET"] == 2
    meta = json.loads(Path(f"{target}.meta.json").read_text())
    assert meta["region_count"] == 2 and meta["etag"] == '"v1"'
    original = target.read_bytes()
    modified = target.stat().st_mtime_ns
    def unchanged(request, timeout):
        assert request.get_header("If-none-match") == '"v1"'
        assert request.get_header("If-modified-since") == meta["last_modified"]
        raise urllib.error.HTTPError(bdb.KLF_URL, 304, "unchanged", {}, None)
    monkeypatch.setattr(bdb.urllib.request, "urlopen", unchanged)
    assert bdb.fetch_klf(tmp_path)["unchanged"]
    assert target.stat().st_mtime_ns == modified
    monkeypatch.setattr(bdb.urllib.request, "urlopen", lambda *a, **kw: Response(dump_bytes(1)))
    with pytest.raises(bdb.BdbError, match="Partial"):
        bdb.fetch_klf(tmp_path)
    assert target.read_bytes() == original
    assert json.loads(Path(f"{target}.meta.json").read_text()) == meta
    assert bdb.fetch_klf(tmp_path, allow_partial=True)["counts"]["GEBIET"] == 1
    assert not list(tmp_path.glob("*.tmp"))


def test_invalid_and_offline_fetch_preserve_cache(tmp_path, monkeypatch):
    target = tmp_path / "klefue.klf"
    target.write_bytes(dump_bytes())
    monkeypatch.setattr(bdb.urllib.request, "urlopen", lambda *a, **kw: Response(b"<html>error</html>"))
    with pytest.raises(bdb.BdbError, match="Structurally"):
        bdb.fetch_klf(tmp_path)
    def offline(*args, **kwargs):
        raise OSError("offline")
    monkeypatch.setattr(bdb.urllib.request, "urlopen", offline)
    with pytest.raises(bdb.BdbError, match="offline"):
        bdb.fetch_klf(tmp_path)
    assert target.read_bytes() == dump_bytes()


def test_cache_resolution(tmp_path, monkeypatch):
    monkeypatch.setenv("TB_BDB_CACHE_DIR", str(tmp_path))
    assert bdb.cache_path() == tmp_path / "klefue.klf"
    assert bdb.cache_path(klf=tmp_path / "local.klf") == tmp_path / "local.klf"
    monkeypatch.delenv("TB_BDB_CACHE_DIR")
    monkeypatch.setenv("TB_PACKAGED", "1")
    monkeypatch.setattr(bdb, "os_user_data_dir", lambda: tmp_path)
    assert bdb.cache_path() == tmp_path / "bdb_cache" / "klefue.klf"
