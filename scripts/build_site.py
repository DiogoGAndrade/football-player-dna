"""Build the static website bundle for Cloudflare Pages (or any static host).

  python scripts/build_site.py --demo     invented players  -> site_demo/   (safe to publish)
  python scripts/build_site.py --real     frozen real model -> data/interim/wp10/site_real/
                                          (needs data/interim/wp10/app_data.json; ignored by Git)

Nothing is uploaded. Deploy the output folder yourself after reviewing docs/release_checklist.md.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fpdna.app import synthetic_app_data  # noqa: E402
from fpdna.app.site import write_site  # noqa: E402
from fpdna.paths import data_dir  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--demo", action="store_true")
    g.add_argument("--real", action="store_true")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    licence = (ROOT / "LICENSE").read_text(encoding="utf-8") if (ROOT / "LICENSE").exists() else ""
    if args.demo:
        data, out = synthetic_app_data(), args.out or ROOT / "site_demo"
    else:
        src = data_dir() / "interim" / "wp10" / "app_data.json"
        if not src.exists():
            raise SystemExit(f"{src} not found. Run scripts/wp10_build.py --no-items first.")
        data = json.loads(src.read_text(encoding="utf-8"))
        out = args.out or data_dir() / "interim" / "wp10" / "site_real"
    for p in write_site(data, out, licence):
        print("wrote", p)
    print(f"{len(data['players'])} players; deploy the folder: {out}")


if __name__ == "__main__":
    main()
