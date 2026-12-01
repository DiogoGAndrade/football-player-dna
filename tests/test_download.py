import hashlib
import re
import zipfile
from dataclasses import replace

import pytest

from fpdna.data.download import IntegrityError, safe_extract, verify
from fpdna.data.sources import LICENCE, SOURCES, required_sources, source


def test_manifest_is_well_formed():
    keys = [s.key for s in SOURCES]
    assert len(keys) == len(set(keys))
    for s in SOURCES:
        assert re.fullmatch(r"[0-9a-f]{32}", s.md5)
        assert s.size > 0
        assert s.url.startswith("https://ndownloader.figshare.com/files/")
    assert LICENCE == "CC BY 4.0"
    assert {s.key for s in required_sources()} == {
        "events", "matches", "players", "teams", "competitions", "eventid2name", "tags2name"}
    assert not source("playerank").required  # quality ranking deliberately excluded


def test_verify_accepts_matching_file_and_rejects_tampering(tmp_path):
    payload = b"hello"
    f = tmp_path / "x.json"
    f.write_bytes(payload)
    src = replace(source("teams"), size=len(payload), md5=hashlib.md5(payload).hexdigest())
    verify(f, src)
    f.write_bytes(b"hellO")
    with pytest.raises(IntegrityError):
        verify(f, src)
    f.write_bytes(b"hello!")
    with pytest.raises(IntegrityError):
        verify(f, src)


def test_safe_extract_rejects_path_traversal(tmp_path):
    archive = tmp_path / "bad.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("../escape.txt", "x")
    with pytest.raises(IntegrityError):
        safe_extract(archive, tmp_path / "out")
    assert not (tmp_path / "escape.txt").exists()


def test_safe_extract_extracts_normal_members(tmp_path):
    archive = tmp_path / "ok.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("events_Italy.json", "[]")
    out = safe_extract(archive, tmp_path / "out")
    assert [p.name for p in out] == ["events_Italy.json"]
