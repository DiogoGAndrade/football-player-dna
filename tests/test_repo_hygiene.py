"""Raw data, caches and secrets must never be committable."""

import shutil
import subprocess

import pytest

from fpdna.paths import PROJECT_ROOT

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git not available")


def _ignored(path: str) -> bool:
    r = subprocess.run(["git", "check-ignore", "-q", "--no-index", path], cwd=PROJECT_ROOT)
    return r.returncode == 0


@pytest.mark.parametrize("path", [
    "data/raw/wyscout/events/events_England.json",
    "data/raw/wyscout/downloads/events.zip",
    "data/raw/wyscout/provenance.json",
    "data/interim/events_England.parquet",
    "anything.zip",
    "out.parquet",
    ".env",
    "notes-private/idea.md",
    ".venv/pyvenv.cfg",
    "src/fpdna.egg-info/PKG-INFO",
])
def test_sensitive_or_large_paths_are_ignored(path):
    assert _ignored(path), path


@pytest.mark.parametrize("path", [
    "README.md", "src/fpdna/data/load.py", "docs/data_provenance.md",
    "reports/phase0/audit_results.json", ".env.example", ".github/workflows/ci.yml",
    "constraints.txt",
])
def test_project_files_are_not_ignored(path):
    assert not _ignored(path), path


def test_no_tracked_files_under_data():
    r = subprocess.run(["git", "ls-files", "data"], cwd=PROJECT_ROOT, capture_output=True,
                       text=True, check=True)
    assert r.stdout.strip() == ""
