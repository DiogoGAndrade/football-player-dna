"""Download the public Wyscout dataset (Pappalardo et al., 2019) into data/raw/wyscout.

Usage:  python scripts/download_data.py [--force]
"""

from __future__ import annotations

import argparse

from fpdna.data.download import download_all
from fpdna.paths import raw_dir


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="re-download even if verified")
    args = parser.parse_args()
    record = download_all(raw_dir(), force=args.force)
    for f in record["files"]:
        print(f"verified {f['file']} (md5 {f['md5']}) -> {len(f['extracted'])} file(s)")
    print(f"provenance written to {raw_dir() / 'provenance.json'}")


if __name__ == "__main__":
    main()
