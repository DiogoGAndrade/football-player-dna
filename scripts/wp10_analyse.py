"""Analyse the evaluators' response files (WP10 exploratory pilot).

Usage:
  python scripts/wp10_analyse.py --responses FPDNA_P01_respostas.json FPDNA_P02_respostas.json \
         FPDNA_P03_respostas.json
Writes to data/interim/wp10/analysis/ (ignored by Git): results_LOCAL.json (per-rater detail),
report_LOCAL.md. Add --public to also write the reduced aggregates (no rater or player identifiers)
to reports/wp10/. Files flagged SYNTHETIC need --allow-synthetic and can never go to --public.

Results are marked PROVISIONAL unless --provenance confirmed is given (the coordinator's own
attestation that each file is one real, independent evaluator). --public needs that attestation
and is refused while an integrity flag is raised.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from fpdna.paths import PROJECT_ROOT, data_dir, reports_dir  # noqa: E402
from fpdna.pilot import analysis as A  # noqa: E402

CFG = json.loads((PROJECT_ROOT / "configs" / "wp10_config.json").read_text(encoding="utf-8"))
OUT = data_dir() / "interim" / "wp10"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--responses", nargs="+", required=True)
    ap.add_argument("--key", default=str(OUT / "pilot_key_LOCAL_ONLY.json"))
    ap.add_argument("--out", default=str(OUT / "analysis"))
    ap.add_argument("--public", action="store_true")
    ap.add_argument("--allow-synthetic", action="store_true")
    ap.add_argument("--provenance", choices=["unverified", "confirmed"], default="unverified")
    args = ap.parse_args()
    key = json.loads(Path(args.key).read_text(encoding="utf-8"))
    responses = [A.load_response(p, key) for p in args.responses]
    synthetic = any(r.get("SYNTHETIC") for r in responses)
    if synthetic and not args.allow_synthetic:
        raise SystemExit("synthetic response file(s) given without --allow-synthetic")
    if synthetic and args.public:
        raise SystemExit("synthetic responses can never be written as public results")
    pids = [r["participant"] for r in responses]
    if len(set(pids)) != len(pids):
        raise SystemExit(f"duplicate participants: {pids}")
    integrity = A.integrity_flags(responses, key)
    doubtful = args.provenance != "confirmed" or bool(integrity["flags"])
    if args.public and doubtful:
        raise SystemExit(
            "--public refused: provenance not confirmed or integrity flags raised: "
            f"{integrity['flags']}"
        )
    res = A.analyse(responses, key, CFG)
    res["integrity"] = integrity
    res["provenance"] = args.provenance
    res["input_sha256"] = {
        r["participant"]: hashlib.sha256(Path(p).read_bytes()).hexdigest()
        for r, p in zip(responses, args.responses, strict=True)
    }
    if args.provenance != "confirmed":
        res["evidence_status"] = (
            "PROVISIONAL DIAGNOSTICS ONLY - PROVENANCE AND INDEPENDENCE NOT "
            "ESTABLISHED - NOT HUMAN VALIDATION"
        )
    elif integrity["flags"]:
        res["evidence_status"] = (
            "EXPLORATORY; PROVENANCE ATTESTED BY THE COORDINATOR, NOT VERIFIABLE FROM THE FILES; "
            "INTEGRITY FLAG RAISED (see Response integrity); NOT PUBLISHABLE; NOT CONFIRMATION"
        )
    if synthetic:
        res["evidence_status"] = "SYNTHETIC TEST DATA - not a result"
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "results_LOCAL.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    (out / "report_LOCAL.md").write_text(A.render_report(res), encoding="utf-8")
    print("written:", out / "results_LOCAL.json", "and report_LOCAL.md")
    if args.public:
        pub = reports_dir() / "wp10"
        pub.mkdir(parents=True, exist_ok=True)
        (pub / "wp10_pilot_aggregates.json").write_text(
            json.dumps(A.public_aggregates(res), indent=1), encoding="utf-8"
        )
        print("public aggregates:", pub / "wp10_pilot_aggregates.json")


if __name__ == "__main__":
    main()
