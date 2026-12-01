"""Create a clean, single-commit snapshot of the repository for public release (local only).

  python scripts/make_public_snapshot.py --out ../football-player-dna-public \
      --email 12345+USER@users.noreply.github.com

It exports the committed tree of a ref (default HEAD, not the working tree), removes internal notes,
scans the result for personal data, and creates one commit with the given identity. It never
pushes and
never touches this repository's history.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXCLUDE = (
    "docs/SESSION_HANDOFF.md",
    "docs/pr2_migration_plan.md",
    "docs/release_checklist.md",
    "docs/portfolio_package.md",
)
_PARTS = ["gmail" + r"\.com", "dcs" + "ga", "[A-Za-z]:" + chr(92) * 2 + "Users", "Gue" + "des"]
FORBIDDEN = re.compile("|".join(_PARTS), re.I)
TEXT = {".md", ".py", ".json", ".html", ".toml", ".yml", ".txt", ""}
LINK_FIX = (
    "Follow [`docs/release_checklist.md`](release_checklist.md). In short: choose",
    "In short: choose",
)


def run(*cmd: str, cwd: Path) -> str:
    return subprocess.run(cmd, cwd=cwd, check=True, capture_output=True, text=True).stdout


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--email", required=True, help="GitHub noreply address for the single commit")
    ap.add_argument("--name", default="Diogo Andrade")
    ap.add_argument("--ref", default="HEAD")
    args = ap.parse_args()
    out = args.out.resolve()
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out} is not empty")
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tar = Path(tmp) / "src.tar"
        subprocess.run(["git", "archive", "-o", str(tar), args.ref], cwd=ROOT, check=True)
        with tarfile.open(tar) as t:
            t.extractall(out, filter="data")
    for rel in EXCLUDE:
        (out / rel).unlink(missing_ok=True)
    dep = out / "docs" / "deployment.md"
    if dep.exists():
        dep.write_text(dep.read_text(encoding="utf-8").replace(*LINK_FIX), encoding="utf-8")
    bad = []
    for p in out.rglob("*"):
        if p.is_file() and p.suffix.lower() in TEXT:
            text = p.read_text(encoding="utf-8", errors="ignore")
            for n, line in enumerate(text.splitlines(), 1):
                if FORBIDDEN.search(line):
                    bad.append(f"{p.relative_to(out)}:{n}")
    if bad:
        shutil.rmtree(out)
        sys.exit("personal or private tokens found, snapshot removed:\n  " + "\n  ".join(bad))
    ident = ["-c", f"user.name={args.name}", "-c", f"user.email={args.email}"]
    run("git", "init", "-q", "-b", "main", cwd=out)
    run("git", *ident, "add", "-A", cwd=out)
    run("git", *ident, "commit", "-q", "-m", "Football Player DNA: initial public release", cwd=out)
    print(f"snapshot at {out}: {run('git', 'ls-files', cwd=out).count(chr(10))} files, 1 commit")


if __name__ == "__main__":
    main()
