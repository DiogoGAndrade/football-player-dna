"""Ingest the evaluators' response files and produce the exploratory WP10 results.

Everything is descriptive and exploratory: no p-values, no pooling of comparator conditions, no
confirmatory claim. Items are decoded to B / C only here, with the private key; the response files
themselves contain left / right / cannot_judge only.
"""

from __future__ import annotations

import json
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

SCHEMA = "fpdna-wp10-responses-1"
CONDITIONS = ("C_far", "C_ctx", "C_near")
ROLES = ("DF", "MD", "FW")
CHOICES = {"left", "right", "cannot_judge", None}


class ResponseError(ValueError):
    """A response file is malformed, from another design, or inconsistent with the key."""


# ----------------------------------------------------------------------------------------------
# Reading and decoding
# ----------------------------------------------------------------------------------------------
def fnv1a(text: str) -> str:
    h = 0x811C9DC5
    for byte in text.encode("utf-8"):
        h = ((h ^ byte) * 0x01000193) & 0xFFFFFFFF
    return f"{h:08x}"


def canonical(item_ids: list[str], answers: dict) -> str:
    """Same canonical string as the questionnaire's checksum (choice, confidence, familiarity)."""
    parts = []
    for item_id in item_ids:
        a = answers.get(item_id) or {}
        fam = a.get("familiarity") or {}

        def s(v):
            return "" if v is None else str(int(v)) if isinstance(v, (int, float)) else str(v)

        parts.append(
            ":".join(
                [
                    item_id,
                    s(a.get("choice")),
                    s(a.get("confidence")),
                    s(fam.get("a")),
                    s(fam.get("left")),
                    s(fam.get("right")),
                ]
            )
        )
    return ";".join(sorted(parts))


def load_response(path: str | Path, key: dict) -> dict:
    obj = json.loads(Path(path).read_text(encoding="utf-8"))
    if obj.get("schema") != SCHEMA:
        raise ResponseError(f"{path}: unknown schema {obj.get('schema')!r}")
    if obj.get("design_version") != key["design_version"]:
        raise ResponseError(f"{path}: design version differs from the key")
    pid = obj.get("participant")
    if pid not in key["plans"]:
        raise ResponseError(f"{path}: unknown participant {pid!r}")
    if not obj.get("consent"):
        raise ResponseError(f"{path}: consent not recorded; the file must not be analysed")
    plan = key["plans"][pid]
    if obj.get("item_order") != [p["item_id"] for p in plan]:
        raise ResponseError(f"{path}: item order differs from the evaluator's package")
    ids = [p["item_id"] for p in plan]
    answers = obj.get("answers", {})
    if set(answers) - set(ids):
        raise ResponseError(f"{path}: answers for unknown items")
    for item_id, a in answers.items():
        if a.get("choice") not in CHOICES:
            raise ResponseError(f"{path}: invalid choice for {item_id}")
        conf = a.get("confidence")
        if conf is not None and conf not in (1, 2, 3):
            raise ResponseError(f"{path}: invalid confidence for {item_id}")
    if obj.get("checksum") != fnv1a(canonical(ids, answers)):
        raise ResponseError(f"{path}: checksum mismatch (file edited or truncated)")
    return obj


def league_pattern(labels: dict, a: str, b: str, c: str) -> str:
    same = {labels[a]["league"] == labels[x]["league"] for x in (b, c)}
    return "same_league" if same == {True} else "cross_league" if same == {False} else "mixed"


def decode(responses: list[dict], key: dict) -> pd.DataFrame:
    """Long table: one row per rater and item, choice decoded to B / C / CJ / None."""
    rows = []
    for obj in responses:
        pid = obj["participant"]
        plan = {p["item_id"]: p for p in key["plans"][pid]}
        for item_id, step in plan.items():
            it = key["items"][item_id]
            lab = key["labels"]
            q = key["queries"][it["query"]]
            a = obj["answers"].get(item_id) or {}
            b_left = step["b_left"]
            shown_left = lab[it["b"] if b_left else it["c"]]
            shown_right = lab[it["c"] if b_left else it["b"]]
            if a.get("left") is not None and (
                a["left"] != f"{shown_left['name']} | {shown_left['team']}"
                or a["right"] != f"{shown_right['name']} | {shown_right['team']}"
            ):
                raise ResponseError(f"{pid}/{item_id}: displayed players differ from the key")
            ch = a.get("choice")
            code = (
                None
                if ch is None
                else "CJ"
                if ch == "cannot_judge"
                else "B"
                if (ch == "left") == b_left
                else "C"
            )
            fam = a.get("familiarity") or {}
            fb, fc = (
                (fam.get("left"), fam.get("right"))
                if b_left
                else (fam.get("right"), fam.get("left"))
            )
            rows.append(
                {
                    "rater": pid,
                    "item": item_id,
                    "query": it["query"],
                    "condition": it["condition"],
                    "role": q["role"],
                    "tertile": q["tertile"],
                    "league_pattern": league_pattern(lab, it["query"], it["b"], it["c"]),
                    "position": step["position"],
                    "choice": code,
                    "confidence": a.get("confidence"),
                    "fam_A": fam.get("a"),
                    "fam_B": fb,
                    "fam_C": fc,
                    "time_ms": a.get("time_ms"),
                    "sessions": obj.get("sessions"),
                }
            )
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------------------------
# Agreement
# ----------------------------------------------------------------------------------------------
def krippendorff_alpha_nominal(units: list[list]) -> dict:
    """Krippendorff's alpha for nominal data; ``units`` is a list of lists of non-missing values.

    Units with fewer than two values are not pairable and are ignored. Returns nan when alpha is
    not defined (nothing pairable, or no variation in the pairable values).
    """
    pairable = [u for u in units if len(u) >= 2]
    cats = sorted({v for u in pairable for v in u})
    n = sum(len(u) for u in pairable)
    out = {"alpha": float("nan"), "units": len(pairable), "values": n, "reason": None}
    if not pairable:
        out["reason"] = "no item has two or more judgeable ratings"
        return out
    idx = {c: i for i, c in enumerate(cats)}
    o = np.zeros((len(cats), len(cats)))
    for u in pairable:
        m = len(u)
        for a, b in combinations(range(m), 2):
            o[idx[u[a]], idx[u[b]]] += 1 / (m - 1)
            o[idx[u[b]], idx[u[a]]] += 1 / (m - 1)
    nc = o.sum(axis=1)
    off = ~np.eye(len(cats), dtype=bool)
    de = (np.outer(nc, nc) * off).sum()
    if len(cats) < 2 or de == 0:
        out["reason"] = "no variation in the pairable ratings"
        return out
    out["alpha"] = float(1 - (n - 1) * (o * off).sum() / de)
    return out


def units_of(df: pd.DataFrame, cj_as_category: bool = False) -> list[list]:
    units = []
    for _, g in df.groupby("item"):
        vals = [v for v in g["choice"] if v in ("B", "C") or (cj_as_category and v == "CJ")]
        units.append(vals)
    return units


def pairwise_agreement(df: pd.DataFrame) -> dict:
    """Mean proportion of agreeing pairs of raters over items judged by both (B / C only)."""
    agree = total = 0
    for _, g in df.groupby("item"):
        vals = [v for v in g["choice"] if v in ("B", "C")]
        for x, y in combinations(vals, 2):
            total += 1
            agree += x == y
    return {"raw_agreement": agree / total if total else float("nan"), "pairs": total}


def alpha_by(df: pd.DataFrame, column: str | None, cj: bool = False) -> dict:
    groups = {"all": df} if column is None else {str(k): g for k, g in df.groupby(column)}
    out = {}
    for k, g in groups.items():
        r = krippendorff_alpha_nominal(units_of(g, cj))
        r.update(pairwise_agreement(g))
        out[k] = r
    return out


def bootstrap_alpha(df: pd.DataFrame, n: int, seed: int) -> dict:
    """Query-clustered bootstrap interval of alpha (queries resampled with replacement)."""
    rng = np.random.default_rng(seed)
    by_q = {q: units_of(g) for q, g in df.groupby("query")}
    queries = sorted(by_q)
    vals = []
    for _ in range(n):
        pick = rng.integers(0, len(queries), len(queries))
        us = [u for i in pick for u in by_q[queries[i]]]
        a = krippendorff_alpha_nominal(us)["alpha"]
        if not np.isnan(a):
            vals.append(a)
    if len(vals) < max(20, n // 10):
        return {"interval": None, "valid_resamples": len(vals)}
    return {
        "interval_95": [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))],
        "valid_resamples": len(vals),
    }


# ----------------------------------------------------------------------------------------------
# Model preference
# ----------------------------------------------------------------------------------------------
def item_share_b(df: pd.DataFrame, min_ratings: int) -> pd.DataFrame:
    """Per item: share of judgeable ratings choosing B; items below ``min_ratings`` excluded."""
    rows = []
    for item, g in df.groupby("item"):
        j = g[g["choice"].isin(["B", "C"])]
        rows.append(
            {
                "item": item,
                "query": g["query"].iloc[0],
                "condition": g["condition"].iloc[0],
                "role": g["role"].iloc[0],
                "tertile": g["tertile"].iloc[0],
                "n_judgeable": len(j),
                "share_b": (j["choice"] == "B").mean() if len(j) else np.nan,
                "usable": len(j) >= min_ratings,
            }
        )
    return pd.DataFrame(rows)


def _cond(items: pd.DataFrame, cond: str) -> pd.DataFrame:
    return items[items["condition"] == cond]


def cluster_mean(items: pd.DataFrame, n: int, seed: int) -> dict:
    """Mean of per-item share B with a query-clustered percentile bootstrap."""
    d = items[items["usable"]]
    if d.empty:
        return {"estimate": None, "items": 0, "queries": 0, "interval_95": None}
    est = float(d["share_b"].mean())
    rng = np.random.default_rng(seed)
    qs = np.array(sorted(d["query"].unique()))
    sums = d.groupby("query")["share_b"].agg(["sum", "count"])
    total = sums.loc[qs, "sum"].to_numpy(float)
    count = sums.loc[qs, "count"].to_numpy(float)
    boots = []
    for _ in range(n):  # same draws as before; numpy indexing instead of pandas lookups
        ix = np.searchsorted(qs, rng.choice(qs, size=len(qs), replace=True))
        boots.append(total[ix].sum() / count[ix].sum())
    return {
        "estimate": est,
        "items": int(len(d)),
        "queries": int(len(qs)),
        "interval_95": [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
    }


def repeat_exposure(df: pd.DataFrame) -> dict:
    """B is shown with the same query A in all three items of a query, so a rater could learn to
    recognise it. Share of B among judgeable ratings by the occurrence (1st, 2nd, 3rd time that
    rater meets the query), in the rater's own order. Descriptive; a rise suggests leakage."""
    d = df.copy()
    d["occurrence"] = d.groupby(["rater", "query"])["position"].rank(method="first").astype(int)
    out = {}
    for k, g in d[d["choice"].isin(["B", "C"])].groupby("occurrence"):
        out[str(k)] = {"judgeable": int(len(g)), "share_b": float((g["choice"] == "B").mean())}
    return {
        "by_occurrence": out,
        "note": "B repeats across the three items of a query; independent random order only "
        "makes this less visible. Read model preference with this limitation.",
    }


# ----------------------------------------------------------------------------------------------
# Full analysis
# ----------------------------------------------------------------------------------------------
def distribution(s: pd.Series) -> dict:
    s = s.dropna()
    return {str(int(k)): int(v) for k, v in s.value_counts().sort_index().items()}


def analyse(responses: list[dict], key: dict, cfg: dict) -> dict:
    df = decode(responses, key)
    an = cfg["analysis"]
    n_boot, seed, floor = an["bootstrap_n"], an["bootstrap_seed"], an["alpha_feasibility_floor"]
    min_r = an["min_ratings_per_item_for_model_agreement"]
    raters = sorted(df["rater"].unique())
    n_items = df["item"].nunique()
    res: dict = {
        "design_version": key["design_version"],
        "n_raters": len(raters),
        "n_items": int(n_items),
        "evidence_status": "EXPLORATORY; not confirmation",
    }
    # completion and missingness
    answered = df.assign(a=df["choice"].notna(), j=df["choice"].isin(["B", "C"]))
    comp = answered.groupby("rater").agg(answered=("a", "sum"), judgeable=("j", "sum"))
    comp["completion"] = comp["answered"] / n_items
    res["completion_by_rater"] = {
        r: {
            "answered": int(x.answered),
            "judgeable": int(x.judgeable),
            "completion": float(x.completion),
        }
        for r, x in comp.iterrows()
    }
    judge = answered[answered["a"]]

    def rate(g):
        return float(g["j"].mean()) if len(g) else None

    res["judgeability_of_answered"] = {
        "overall": rate(judge),
        **{
            col: {str(k): rate(g) for k, g in judge.groupby(col)}
            for col in ("condition", "role", "tertile", "league_pattern", "rater")
        },
    }
    per_item = df.groupby("item")["choice"].apply(lambda s: int(s.isin(["B", "C"]).sum()))
    res["items_with_ratings"] = {f">={k}": float((per_item >= k).mean()) for k in (1, 2, 3)}
    res["familiarity"] = {c: distribution(df[c]) for c in ("fam_A", "fam_B", "fam_C")}
    res["confidence"] = distribution(df["confidence"])
    t = df["time_ms"].dropna() / 1000
    res["time_seconds_per_item"] = (
        {
            "median": float(t.median()),
            "mean": float(t.mean()),
            "p90": float(t.quantile(0.9)),
            "total_hours_by_rater": {
                r: float(g["time_ms"].sum() / 3.6e6) for r, g in df.groupby("rater")
            },
        }
        if len(t)
        else None
    )
    # agreement
    agree = {
        "overall": alpha_by(df, None)["all"],
        "by_condition": alpha_by(df, "condition"),
        "by_role": alpha_by(df, "role"),
        "cj_as_category": alpha_by(df, None, cj=True)["all"],
        "bootstrap_overall": bootstrap_alpha(df, n_boot, seed),
    }
    agree["leave_one_rater_out"] = {
        r: alpha_by(df[df["rater"] != r], None)["all"]["alpha"] for r in raters
    }
    res["agreement"] = agree
    # model preference
    items = item_share_b(df, min_r)
    res["items_usable_for_model_agreement"] = int(items["usable"].sum())
    pref: dict = {}
    for cond in CONDITIONS:
        sub = items[items["condition"] == cond]
        a_cond = agree["by_condition"].get(cond, {}).get("alpha", float("nan"))
        readable = bool(not np.isnan(a_cond) and a_cond >= floor)
        pref[cond] = {
            "agreement_alpha": None if np.isnan(a_cond) else a_cond,
            "agreement_sufficient_provisional": readable,
            "share_b": cluster_mean(sub, n_boot, seed),
            "by_role": {g: cluster_mean(sub[sub["role"] == g], n_boot, seed) for g in ROLES},
            "by_tertile": {
                str(g): cluster_mean(sub[sub["tertile"] == g], n_boot, seed) for g in range(3)
            },
            "interpretation": (
                "read as descriptive (alpha >= floor)"
                if readable
                else "agreement insufficient or not estimable: do not interpret the share"
            ),
        }
        pref[cond]["leave_one_rater_out_share_b"] = {
            r: cluster_mean(
                _cond(item_share_b(df[df["rater"] != r], min(min_r, len(raters) - 1)), cond),
                200,
                seed,
            )["estimate"]
            for r in raters
        }
        pref[cond]["by_rater_share_b"] = {
            r: (
                lambda g: float(
                    (g["choice"] == "B").sum() / max(1, g["choice"].isin(["B", "C"]).sum())
                )
            )(df[(df["rater"] == r) & (df["condition"] == cond)])
            for r in raters
        }
    res["model_preference"] = pref
    res["repeat_exposure_diagnostic"] = repeat_exposure(df)
    res["feasibility_reading"] = {
        "all_raters_complete_ge_80pct": bool((comp["completion"] >= 0.8).all()),
        "items_with_ge2_judgeable_ratings_ge_70pct": bool(res["items_with_ratings"][">=2"] >= 0.7),
        "overall_alpha_ge_floor_provisional": bool(
            not np.isnan(agree["overall"]["alpha"]) and agree["overall"]["alpha"] >= floor
        ),
        "conditions_alpha_ge_floor": {
            c: pref[c]["agreement_sufficient_provisional"] for c in CONDITIONS
        },
        "c_far_share_b_is_a_diagnostic_not_a_gate": pref["C_far"]["share_b"]["estimate"],
        "note": "descriptive reading of feasibility; no success threshold on model agreement",
    }
    res["limitations"] = LIMITATIONS
    return res


LIMITATIONS = [
    "The model neighbour B appears with the same query in all three items of that query; raters "
    "could notice it (see the repeat-exposure diagnostic and the final debrief question).",
    "Three evaluators and 18 queries: intervals are very wide and alpha is unstable.",
    "Exploratory pilot; nothing here is independent confirmation or validation of the model.",
    "Agreement among evaluators is not football ground truth; a panel can share a bias.",
    "C_far is an easy control, C_ctx is location-only (not a team or tactical control), "
    "C_near is a weak rank 1 versus 11-30 contrast; no reputation or team-strength matching.",
    "Cannot-judge answers are missing data (never imputed); cross-league items may be missed.",
    "Rank 1 is a fragile target (WP9: lists shift between parts); one season, one provider.",
    "No p-values; conditions are never pooled; no subset is chosen after seeing ratings.",
]


def integrity_flags(responses: list[dict], key: dict) -> dict:
    """Data-quality checks a checksum cannot make: do the files look independently produced?

    Added after the first response files were received (a safeguard, not part of the registered
    scientific analysis; it changes no estimate). ``flags`` is non-empty when familiarity, which
    is personal, is identical player by player in every pair of raters. The other figures are
    descriptive. An empty list does NOT establish that the responses are human or independent.
    """
    df = decode(responses, key)
    fam: dict = {}
    for obj in responses:
        plan = {p["item_id"]: p for p in key["plans"][obj["participant"]]}
        seen: dict = {}
        for item_id, a in obj["answers"].items():
            it, step = key["items"][item_id], plan[item_id]
            left, right = (it["b"], it["c"]) if step["b_left"] else (it["c"], it["b"])
            f = a.get("familiarity") or {}
            for code, value in (
                (it["query"], f.get("a")),
                (left, f.get("left")),
                (right, f.get("right")),
            ):
                if value is not None:
                    seen.setdefault(code, set()).add(value)
        fam[obj["participant"]] = {k: tuple(sorted(v)) for k, v in seen.items()}
    pairs = list(combinations(sorted(fam), 2))
    same_fam = {}
    for x, y in pairs:
        shared = sorted(set(fam[x]) & set(fam[y]))
        same_fam[f"{x}-{y}"] = {
            "players": len(shared),
            "identical": sum(fam[x][k] == fam[y][k] for k in shared),
            "distinct_values": len({fam[x][k] for k in shared}),
        }
    flags = []
    if pairs and all(
        v["players"] >= 20 and v["identical"] == v["players"] and v["distinct_values"] >= 2
        for v in same_fam.values()
    ):
        flags.append("familiarity is identical player by player in every pair of raters")
    conf = df.pivot(index="item", columns="rater", values="confidence")
    return {
        "flags": flags,
        "familiarity_by_player": same_fam,
        "items_with_identical_confidence_all_raters": int(
            (conf.nunique(axis=1, dropna=False) == 1).sum()
        ),
        "cannot_judge_total": int((df["choice"] == "CJ").sum()),
        "active_minutes_by_rater": {
            r: float(g["time_ms"].sum() / 60000) for r, g in df.groupby("rater")
        },
    }


def public_aggregates(res: dict) -> dict:
    """Reduced result safe to commit: no rater codes, no player or item identifiers."""
    pub = json.loads(json.dumps(res))
    for k in ("completion_by_rater",):
        pub[k] = {
            "min": min(v["completion"] for v in res[k].values()),
            "max": max(v["completion"] for v in res[k].values()),
        }
    pub["judgeability_of_answered"].pop("rater", None)
    if pub["time_seconds_per_item"]:
        pub["time_seconds_per_item"].pop("total_hours_by_rater", None)
    pub["agreement"]["leave_one_rater_out"] = {
        "min": float(np.nanmin(list(res["agreement"]["leave_one_rater_out"].values()))),
        "max": float(np.nanmax(list(res["agreement"]["leave_one_rater_out"].values()))),
    }
    for c in CONDITIONS:
        pub["model_preference"][c].pop("by_rater_share_b", None)
        pub["model_preference"][c].pop("leave_one_rater_out_share_b", None)
    return pub


def render_report(res: dict) -> str:
    """Markdown results report. Numbers come straight from ``res``; wording is fixed."""

    def f(x, d=2):
        return "n/a" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.{d}f}"

    ag = res["agreement"]
    lines = [
        "# WP10 exploratory pilot: results report",
        "",
        f"**Evidence status: {res['evidence_status']}.** Design `{res['design_version']}`; "
        f"{res['n_raters']} raters, {res['n_items']} items per rater.",
        "",
        "## 1. Completion and burden",
        "",
    ]
    for r, v in res["completion_by_rater"].items():
        lines.append(
            f"- {r}: answered {v['answered']}/{res['n_items']} "
            f"({f(100 * v['completion'], 0)}%), judgeable {v['judgeable']}"
        )
    t = res["time_seconds_per_item"]
    if t:
        lines.append(
            f"- Active time per item: median {f(t['median'], 0)} s, mean {f(t['mean'], 0)} s, "
            f"90th percentile {f(t['p90'], 0)} s."
        )
    lines += [
        "",
        "## 2. Judgeability and missingness",
        "",
        f"Judgeable share of answered items: {f(res['judgeability_of_answered']['overall'])}. "
        f"Items with at least 1, 2, 3 judgeable ratings: "
        + ", ".join(f"{k} {f(v)}" for k, v in res["items_with_ratings"].items())
        + ".",
        "",
    ]
    for col in ("condition", "role", "tertile", "league_pattern"):
        lines.append(
            f"- by {col}: "
            + ", ".join(f"{k} {f(v)}" for k, v in res["judgeability_of_answered"][col].items())
        )
    lines += [
        "",
        "## 3. Familiarity and confidence",
        "",
        f"Familiarity (1 none, 2 little, 3 well) A/B/C: {res['familiarity']}. "
        f"Confidence (1-3): {res['confidence']}.",
        "",
        "## 4. Inter-rater agreement (Krippendorff alpha, nominal)",
        "",
        f"- Overall: alpha {f(ag['overall']['alpha'])} (units {ag['overall']['units']}, raw "
        f"agreement {f(ag['overall']['raw_agreement'])}); bootstrap "
        f"{ag['bootstrap_overall'].get('interval_95')}.",
        f"- With cannot-judge as a category: alpha {f(ag['cj_as_category']['alpha'])}.",
    ]
    for c, v in ag["by_condition"].items():
        lines.append(
            f"- {c}: alpha {f(v['alpha'])}, raw agreement {f(v['raw_agreement'])} "
            f"({v['units']} pairable items)" + (f"; {v['reason']}" if v["reason"] else "")
        )
    for g, v in ag["by_role"].items():
        lines.append(f"- {g}: alpha {f(v['alpha'])}, raw agreement {f(v['raw_agreement'])}")
    lines.append(f"- Leave-one-rater-out alpha: {ag['leave_one_rater_out']}.")
    lines += [
        "",
        "## 5. Share choosing the model neighbour B, per comparator condition",
        "",
        "A condition is interpreted only if its own alpha reaches the provisional 0.40 floor.",
        "",
    ]
    for c, v in res["model_preference"].items():
        s = v["share_b"]
        lines.append(
            f"- **{c}**: share B {f(s['estimate'])} (95% query-clustered interval "
            f"{s['interval_95']}; {s['items']} items, {s['queries']} queries); alpha "
            f"{f(v['agreement_alpha'])}; **{v['interpretation']}**."
        )
    rep = res["repeat_exposure_diagnostic"]["by_occurrence"]
    lines += [
        "",
        "Repeat-exposure diagnostic (share B by 1st/2nd/3rd time the rater meets a query): "
        + ", ".join(f"{k}: {f(v['share_b'])} (n={v['judgeable']})" for k, v in rep.items())
        + ".",
    ]
    integ = res.get("integrity")
    if integ:
        lines += [
            "",
            "## Response integrity",
            "",
            f"- Provenance: {res.get('provenance')}.",
            f"- Flags: {'; '.join(integ['flags']) or 'none (not proof of provenance)'}.",
            "- Items with identical confidence from all raters: "
            f"{integ['items_with_identical_confidence_all_raters']}.",
            f"- Cannot-judge answers: {integ['cannot_judge_total']}.",
        ]
        lines += [f"- Input SHA-256 {k}: {v}" for k, v in res.get("input_sha256", {}).items()]
    lines += ["", "## 6. Feasibility reading", ""]
    lines += [f"- {k}: {v}" for k, v in res["feasibility_reading"].items()]
    lines += ["", "## 7. Limitations", ""] + [f"- {x}" for x in res["limitations"]]
    return "\n".join(lines) + "\n"
