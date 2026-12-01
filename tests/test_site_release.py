"""Static-site bundle and public-release hygiene checks (no dataset needed)."""

import base64
import hashlib
import re
import subprocess
from pathlib import Path

from fpdna.app import synthetic_app_data
from fpdna.app.site import minimise, write_site

ROOT = Path(__file__).resolve().parents[1]


def _tracked():
    out = subprocess.run(
        ["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=False
    ).stdout.split("\n")
    return [f for f in out if f]


def test_site_bundle_has_matching_csp_hashes_and_no_external_requests(tmp_path):
    write_site(synthetic_app_data(), tmp_path, "MIT")
    html = (tmp_path / "index.html").read_text(encoding="utf-8")
    headers = (tmp_path / "_headers").read_text(encoding="utf-8")
    assert {p.name for p in tmp_path.iterdir()} == {
        "index.html", "_headers", "DATA_NOTICE.txt", "LICENSE",
    }
    for body in re.findall(r"<(?:script|style)>(.*?)</(?:script|style)>", html, flags=re.S):
        h = "sha256-" + base64.b64encode(hashlib.sha256(body.encode()).digest()).decode()
        assert f"'{h}'" in headers
    assert "'unsafe-inline'" not in headers and "frame-ancestors 'none'" in headers
    assert "connect-src 'none'" in headers and "nosniff" in headers
    for bad in ("<script src", "<link", "fetch(", "XMLHttpRequest", "googletag", "analytics"):
        assert bad not in html


def test_demo_site_is_synthetic_and_carries_no_study_data(tmp_path):
    write_site(synthetic_app_data(), tmp_path)
    text = (tmp_path / "index.html").read_text(encoding="utf-8").lower()
    assert '"version":"synthetic"' in text and "demo player 0" in text
    for private in ("nonce", "evaluator", "pilot_key", "p01", "respostas", "assignment"):
        assert private not in text


def test_licence_and_no_private_files_tracked():
    files = _tracked()
    assert (ROOT / "LICENSE").is_file()
    assert "Diogo Andrade" in (ROOT / "LICENSE").read_text(encoding="utf-8")
    for f in files:
        low = f.lower()
        assert not low.startswith(("data/", "site_demo/")), f
        assert "respostas" not in low and "local_only" not in low and "pilot_key" not in low, f
        assert not low.endswith((".env", ".pem", ".key")), f


def test_public_build_of_real_data_drops_birth_year_and_source_ids():
    d = synthetic_app_data(12)
    d["version"] = "real-like"
    out = minimise(d)
    assert all("y" not in p and p["id"].startswith("p") for p in out["players"])
    assert all(p["n"] == q["n"] for p, q in zip(out["players"], d["players"], strict=True))
    assert minimise(synthetic_app_data(12))["players"][0]["y"] == "1990"
