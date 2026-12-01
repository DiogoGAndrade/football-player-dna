"""Generate the private answer key and the three evaluator packages from the local pilot items.

Output (all in the ignored data/interim/wp10/): pilot_key_LOCAL_ONLY.json (never given to
evaluators) and packages/<PID>/ with ONE questionnaire HTML and a README each. Nothing is sent.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from fpdna.paths import PROJECT_ROOT, data_dir  # noqa: E402
from fpdna.pilot import questionnaire as Q  # noqa: E402

CFG = json.loads((PROJECT_ROOT / "configs" / "wp10_config.json").read_text(encoding="utf-8"))
OUT = data_dir() / "interim" / "wp10"


def main() -> None:
    payload = json.loads((OUT / "pilot_items_LOCAL_ONLY.json").read_text(encoding="utf-8"))
    pids = CFG["evaluators"]
    key = Q.build_key(payload, pids, CFG["seeds"])
    (OUT / "pilot_key_LOCAL_ONLY.json").write_text(
        json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    manifest = {}
    for pid in pids:
        pkg = Q.package_json(payload, pid, CFG["seeds"])
        info = Q.write_package(pkg, OUT / "packages" / pid)
        leaks = Q.leak_scan(Path(info["html"]).read_text(encoding="utf-8"))
        if leaks:
            raise SystemExit(f"LEAK in package {pid}: {leaks}")
        manifest[pid] = {**info, "items": len(pkg["items"]), "nonce": pkg["nonce"]}
        print(pid, info["html"], len(pkg["items"]), "items")
    (OUT / "packages" / "manifest_LOCAL_ONLY.json").write_text(
        json.dumps(manifest, indent=1), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
