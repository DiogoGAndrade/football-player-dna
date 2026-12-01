"""Football Player DNA app: build the offline page and serve it on http://127.0.0.1:8765/.

  python scripts/run_app.py            real local data (needs data/interim/wp10/app_data.json, made
                                       by scripts/wp10_build.py from the frozen model)
  python scripts/run_app.py --demo     invented players; works on a fresh checkout
  python scripts/run_app.py --build-only   write the HTML and exit (no server)

The page is written to data/interim/wp10/app/ (real) or data/interim/wp10/app_demo/ (demo), both
ignored by Git: real player rankings are never committed or published automatically.
"""

from __future__ import annotations

import argparse
import contextlib
import functools
import http.server
import json
import sys
import threading
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from fpdna.app import build_html, synthetic_app_data  # noqa: E402
from fpdna.paths import data_dir  # noqa: E402

BASE = data_dir() / "interim" / "wp10"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--build-only", action="store_true")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()
    if args.demo:
        data, out = synthetic_app_data(), BASE / "app_demo"
    else:
        src = BASE / "app_data.json"
        if not src.exists():
            raise SystemExit(
                f"{src} not found. Build it first: python scripts/wp10_build.py "
                "--no-items   (or use --demo)"
            )
        data, out = json.loads(src.read_text(encoding="utf-8")), BASE / "app"
    out.mkdir(parents=True, exist_ok=True)
    page = out / "index.html"
    page.write_text(build_html(data), encoding="utf-8")
    print("page:", page, f"({len(data['players'])} players)")
    if args.build_only:
        return
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(out))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    url = f"http://127.0.0.1:{args.port}/"
    print("serving", url, "(Ctrl+C to stop)")
    if not args.no_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    with contextlib.suppress(KeyboardInterrupt):
        srv.serve_forever()


if __name__ == "__main__":
    main()
