"""Download the pinned public files, verify size and MD5, and extract archives safely."""

from __future__ import annotations

import hashlib
import json
import shutil
import urllib.request
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from fpdna.data.sources import SourceFile, required_sources

USER_AGENT = "fpdna-research-download/0.1 (+public figshare dataset)"


class IntegrityError(RuntimeError):
    """A downloaded file does not match the pinned size or checksum."""


def md5sum(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.md5()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def verify(path: Path, src: SourceFile) -> None:
    size = path.stat().st_size
    if size != src.size:
        raise IntegrityError(f"{path.name}: size {size} != pinned {src.size}")
    digest = md5sum(path)
    if digest != src.md5:
        raise IntegrityError(f"{path.name}: md5 {digest} != pinned {src.md5}")


def safe_extract(archive: Path, dest: Path) -> list[Path]:
    """Extract a zip, refusing members that would land outside ``dest``."""
    dest = dest.resolve()
    dest.mkdir(parents=True, exist_ok=True)
    out: list[Path] = []
    with zipfile.ZipFile(archive) as zf:
        for member in zf.infolist():
            if member.is_dir():
                continue
            target = (dest / member.filename).resolve()
            if dest not in target.parents:
                raise IntegrityError(f"unsafe path in {archive.name}: {member.filename}")
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(member) as fin, target.open("wb") as fout:
                shutil.copyfileobj(fin, fout)
            out.append(target)
    return out


def fetch(src: SourceFile, raw_dir: Path, force: bool = False) -> Path:
    """Download one file into ``raw_dir/downloads`` unless a verified copy exists."""
    downloads = raw_dir / "downloads"
    downloads.mkdir(parents=True, exist_ok=True)
    path = downloads / src.filename
    if path.exists() and not force:
        verify(path, src)
        return path
    tmp = path.with_suffix(path.suffix + ".part")
    req = urllib.request.Request(src.url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as resp, tmp.open("wb") as fh:
        shutil.copyfileobj(resp, fh)
    verify(tmp, src)
    tmp.replace(path)
    return path


def download_all(raw_dir: Path, sources: tuple[SourceFile, ...] | None = None,
                 force: bool = False) -> dict:
    """Fetch, verify and extract the sources; write a local provenance record."""
    sources = sources or required_sources()
    record = {"retrieved_utc": datetime.now(UTC).isoformat(timespec="seconds"), "files": []}
    for src in sources:
        path = fetch(src, raw_dir, force=force)
        entry = {"key": src.key, "file": src.filename, "url": src.url,
                 "article_doi": src.article_doi, "md5": src.md5, "size": src.size}
        if path.suffix == ".zip":
            extracted = safe_extract(path, raw_dir / src.key)
            entry["extracted"] = sorted(p.relative_to(raw_dir).as_posix() for p in extracted)
        else:
            target = raw_dir / src.filename
            shutil.copy2(path, target)
            entry["extracted"] = [target.relative_to(raw_dir).as_posix()]
        record["files"].append(entry)
    (raw_dir / "provenance.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    return record
