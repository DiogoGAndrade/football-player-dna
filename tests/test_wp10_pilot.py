"""WP10 pilot: selection determinism, package blinding, answer coding, leakage and analysis (all
synthetic; no real player, rating or evaluator)."""

from __future__ import annotations

import copy
import json

import numpy as np
import pytest

from fpdna.pilot import analysis as A
from fpdna.pilot import questionnaire as Q
from fpdna.pilot import selection as SEL
from fpdna.pilot import synthetic as SY

CFG = {
    "analysis": {
        "alpha_feasibility_floor": 0.4,
        "bootstrap_n": 200,
        "bootstrap_seed": 5,
        "min_ratings_per_item_for_model_agreement": 2,
    }
}
PIDS = ("P01", "P02", "P03")


# ------------------------------------------------------------------------------ selection
def toy_world(n=240, seed=0):
    rng = np.random.default_rng(seed)
    codes = np.array([f"p{i:03d}" for i in range(n)])
    role = np.array(["DF", "MD", "FW"] * (n // 3))
    z = rng.normal(size=(n, 4))
    d = np.sqrt(((z[:, None] - z[None]) ** 2).sum(-1))
    zl = rng.normal(size=(n, 2))
    dl = np.sqrt(((zl[:, None] - zl[None]) ** 2).sum(-1))
    team = rng.integers(0, 40, n)
    person = np.arange(n)
    pool = (role[:, None] == role[None]) & (team[:, None] != team[None]) & ~np.eye(n, dtype=bool)
    minutes = rng.uniform(900, 2600, n)
    return codes, role, d, dl, pool, minutes, person


def test_tertiles_are_within_role_and_balanced():
    codes, role, *_ = toy_world()
    c10 = np.random.default_rng(1).uniform(0, 10, len(codes))
    t = SEL.stability_tertiles(c10, role, 7, codes)
    for g in SEL.ROLES:
        sizes = np.bincount(t[role == g], minlength=3)
        assert sizes.max() - sizes.min() <= 1
        assert c10[(role == g) & (t == 0)].max() <= c10[(role == g) & (t == 2)].min()


def test_query_selection_is_seeded_blind_to_names_and_complete():
    codes, role, *_ = toy_world()
    c10 = np.random.default_rng(1).uniform(0, 10, len(codes))
    t = SEL.stability_tertiles(c10, role, 7, codes)
    a, reserve = SEL.select_queries(codes, role, t, 99, 2)
    b, _ = SEL.select_queries(codes, role, t, 99, 2)
    c, _ = SEL.select_queries(codes, role, t, 100, 2)
    assert a == b and a != c and len(a) == 18 and len(set(a)) == 18
    for g in SEL.ROLES:
        for k in range(3):
            assert sum((role[i] == g and t[i] == k) for i in a) == 2
    assert not set(a) & {j for v in reserve.values() for j in v}


def test_triplet_rules_and_determinism():
    codes, role, d, dl, pool, minutes, person = toy_world()
    for i in range(0, 30):
        t1 = SEL.build_triplet(i, d, dl, pool, minutes, person, codes, 3)
        t2 = SEL.build_triplet(i, d, dl, pool, minutes, person, codes, 3)
        assert t1 == t2
        assert not t1.problems, t1.problems
        order = SEL.pool_order(d[i], pool[i], codes, 3)
        assert t1.b == order[0]
        members = {i, t1.b, *t1.comparators.values()}
        assert len(members) == 5  # all distinct
        for j in t1.comparators.values():
            assert pool[i, j] and role[j] == role[i]
            assert abs(minutes[j] - minutes[t1.b]) <= 0.25 * minutes[t1.b] + 1e-9
        assert 11 <= t1.ranks["C_near"] <= 30
        assert t1.ranks["C_ctx"] > 10
        assert t1.ranks["C_far"] > t1.pool_size // 2


def test_condition_that_cannot_be_built_is_reported_not_substituted():
    codes, role, d, dl, pool, minutes, person = toy_world()
    tiny = pool.copy()
    i = 0
    keep = np.flatnonzero(tiny[i])[:12]  # a pool of 12: ranks 11-30 nearly empty
    tiny[i, :] = False
    tiny[i, keep] = True
    t = SEL.build_triplet(i, d, dl, tiny, np.full(len(codes), 1000.0), person, codes, 3)
    assert "C_near" not in t.comparators or t.ranks["C_near"] <= 12
    only_one = pool.copy()
    only_one[i, :] = False
    only_one[i, np.flatnonzero(pool[i])[0]] = True
    t = SEL.build_triplet(i, d, dl, only_one, minutes, person, codes, 3)
    assert t.comparators == {} and len(t.problems) == 3


def test_same_person_never_used_as_comparator():
    codes, role, d, dl, pool, minutes, person = toy_world()
    person = person.copy()
    i = 0
    b = SEL.pool_order(d[i], pool[i], codes, 3)[0]
    twin = SEL.pool_order(d[i], pool[i], codes, 3)[20]
    person[twin] = person[b]
    t = SEL.build_triplet(i, d, dl, pool, minutes, person, codes, 3)
    assert twin not in t.comparators.values()


# ------------------------------------------------------------------------------ packages
@pytest.fixture(scope="module")
def world():
    payload, key = SY.synthetic_key(3)
    return payload, key


def test_payload_has_54_items_18_queries(world):
    payload, _ = world
    assert payload["n_items"] == 54 and payload["n_queries"] == 18
    assert len({it["item_id"] for it in payload["items"]}) == 54


def test_packages_do_not_leak_condition_rank_stratum_or_B_identity(world):
    payload, key = world
    for pid in PIDS:
        pkg = Q.package_json(payload, pid, SY.SEEDS)
        html = Q.render_html(pkg)
        assert Q.leak_scan(html) == []
        blob = json.dumps(pkg)
        for it in payload["items"]:
            assert it["condition"] not in blob
        for k in ("condition", "rank", "tertile", "band", "profile", "b_left", "model", "query"):
            assert f'"{k}' not in blob
        assert set(pkg["items"][0]) == {"id", "a", "l", "r"}
        assert "</script" not in json.dumps(pkg).replace("<\\/", "")


def test_leak_scan_detects_a_planted_leak(world):
    payload, _ = world
    pkg = Q.package_json(payload, "P01", SY.SEEDS)
    pkg["items"][0]["condition"] = "C_far"
    assert Q.leak_scan(Q.render_html(pkg))


def test_order_and_sides_are_independent_per_evaluator(world):
    _, key = world
    orders = {p: [s["item_id"] for s in key["plans"][p]] for p in PIDS}
    assert len({tuple(o) for o in orders.values()}) == 3
    assert all(sorted(o) == sorted(orders["P01"]) for o in orders.values())
    sides = {
        p: [s["b_left"] for s in sorted(key["plans"][p], key=lambda s: s["item_id"])] for p in PIDS
    }
    assert sides["P01"] != sides["P02"] != sides["P03"]
    share = np.mean([x for v in sides.values() for x in v])
    assert 0.3 < share < 0.7


def test_plan_is_deterministic(world):
    payload, _ = world
    assert Q.evaluator_plan(payload["items"], "P01", SY.SEEDS) == Q.evaluator_plan(
        payload["items"], "P01", SY.SEEDS
    )


def test_html_has_no_network_calls_and_a_restrictive_csp():
    html = Q.TEMPLATE.read_text(encoding="utf-8")
    for bad in (
        "fetch(",
        "XMLHttpRequest",
        "WebSocket",
        "sendBeacon",
        "http://",
        "https://",
        "<script src",
        "<link ",
        "document.cookie",
    ):
        assert bad not in html, bad
    assert "connect-src 'none'" in html and "default-src 'none'" in html


# ------------------------------------------------------------------------------ answer coding
def _responses(key, rng, p_b=None, p_cj=0.1, completion=1.0, bias=(0, 0, 0)):
    p_b = p_b or {"C_far": 0.9, "C_ctx": 0.7, "C_near": 0.55}
    return [
        SY.synthesise_response(key, pid, p_b, p_cj, rng, completion, bias=b)
        for pid, b in zip(PIDS, bias, strict=True)
    ]


def test_answer_coding_left_right_to_B_C(world):
    _, key = world
    rng = np.random.default_rng(0)
    for p_b, expect in (
        ({"C_far": 1.0, "C_ctx": 1.0, "C_near": 1.0}, "B"),
        ({"C_far": 0.0, "C_ctx": 0.0, "C_near": 0.0}, "C"),
    ):
        resp = _responses(key, rng, p_b, p_cj=0.0)
        df = A.decode(resp, key)
        assert set(df["choice"]) == {expect}
    resp = _responses(key, rng, None, p_cj=1.0)
    assert set(A.decode(resp, key)["choice"]) == {"CJ"}


def test_unanswered_items_are_missing_not_cj(world):
    _, key = world
    resp = _responses(key, np.random.default_rng(1), p_cj=0.0, completion=0.5)
    df = A.decode(resp, key)
    assert df["choice"].isna().sum() == 3 * 27
    assert not (df["choice"] == "CJ").any()


def test_decode_rejects_displayed_player_mismatch(world):
    _, key = world
    resp = _responses(key, np.random.default_rng(2))
    bad = copy.deepcopy(resp)
    first = bad[0]["item_order"][0]
    bad[0]["answers"][first]["left"], bad[0]["answers"][first]["right"] = (
        bad[0]["answers"][first]["right"],
        bad[0]["answers"][first]["left"],
    )
    with pytest.raises(A.ResponseError):
        A.decode(bad, key)


def test_load_response_validates_checksum_consent_order(tmp_path, world):
    _, key = world
    resp = _responses(key, np.random.default_rng(3))[0]
    p = tmp_path / "r.json"
    p.write_text(json.dumps(resp), encoding="utf-8")
    assert A.load_response(p, key)["participant"] == "P01"
    for mutate in (
        lambda r: r["answers"][r["item_order"][0]].update(
            choice="left" if r["answers"][r["item_order"][0]]["choice"] != "left" else "right"
        ),
        lambda r: r.update(consent=False),
        lambda r: r.update(item_order=list(reversed(r["item_order"]))),
        lambda r: r.update(participant="P09"),
        lambda r: r.update(schema="other"),
    ):
        bad = copy.deepcopy(resp)
        mutate(bad)
        p.write_text(json.dumps(bad), encoding="utf-8")
        with pytest.raises(A.ResponseError):
            A.load_response(p, key)


def test_javascript_and_python_checksums_agree_on_a_fixed_example():
    # fnv1a of the canonical string (known value computed with the reference algorithm)
    assert A.fnv1a("") == "811c9dc5"
    assert A.fnv1a("a") == "e40c292c"
    assert (
        A.canonical(
            ["I02", "I01"],
            {
                "I01": {
                    "choice": "left",
                    "confidence": 2,
                    "familiarity": {"a": 1, "left": 2, "right": 3},
                }
            },
        )
        == "I01:left:2:1:2:3;I02:::::"
    )


# ------------------------------------------------------------------------------ agreement
def brute_alpha(units):
    """Alpha from its definition: observed vs expected disagreement over value pairs."""
    vals = [v for u in units if len(u) > 1 for v in u]
    n = len(vals)
    do = (
        sum(
            sum(x != y for i, x in enumerate(u) for j, y in enumerate(u) if i != j) / (len(u) - 1)
            for u in units
            if len(u) > 1
        )
        / n
    )
    de = sum(x != y for i, x in enumerate(vals) for j, y in enumerate(vals) if i != j) / (
        n * (n - 1)
    )
    return 1 - do / de


def test_alpha_matches_known_values():
    perfect = A.krippendorff_alpha_nominal([["B", "B", "B"], ["C", "C", "C"], ["B", "B"]])
    assert perfect["alpha"] == pytest.approx(1.0)
    a = [1, 2, 3, 3, 2, 1, 4, 1, 2, 5, 1, 3]
    b = [1, 2, 3, 3, 2, 2, 4, 1, 2, 5, 1, 3]
    r = A.krippendorff_alpha_nominal([[x, y] for x, y in zip(a, b, strict=True)])
    assert r["alpha"] == pytest.approx(brute_alpha([[x, y] for x, y in zip(a, b, strict=True)]))
    units = [["B", "B", "C"], ["C", "C"], ["B", "C", "C", "B"], ["B", "B"], ["C", "B"]]
    assert A.krippendorff_alpha_nominal(units)["alpha"] == pytest.approx(brute_alpha(units))
    rng = np.random.default_rng(0)
    noise = A.krippendorff_alpha_nominal(
        [[("B" if rng.random() < 0.5 else "C") for _ in range(3)] for _ in range(3000)]
    )
    assert abs(noise["alpha"]) < 0.05
    assert np.isnan(A.krippendorff_alpha_nominal([["B", "B"], ["B", "B"]])["alpha"])
    assert np.isnan(A.krippendorff_alpha_nominal([["B"], ["C"]])["alpha"])


def test_alpha_with_missing_values_and_single_rater_units():
    r = A.krippendorff_alpha_nominal([["B", "B"], ["B"], ["C", "C"], ["C", "B", "C"]])
    assert r["units"] == 3 and 0 < r["alpha"] < 1


# ------------------------------------------------------------------------------ end to end
@pytest.fixture(scope="module")
def e2e(world):
    _, key = world
    rng = np.random.default_rng(10)
    resp = _responses(key, rng, {"C_far": 0.95, "C_ctx": 0.5, "C_near": 0.5}, p_cj=0.15)
    return key, resp, A.analyse(resp, key, CFG)


def test_pipeline_outputs_are_complete(e2e):
    key, resp, res = e2e
    for k in (
        "completion_by_rater",
        "judgeability_of_answered",
        "items_with_ratings",
        "familiarity",
        "confidence",
        "time_seconds_per_item",
        "agreement",
        "model_preference",
        "feasibility_reading",
        "limitations",
    ):
        assert k in res
    assert res["n_raters"] == 3 and res["n_items"] == 54
    assert all(v["completion"] == 1.0 for v in res["completion_by_rater"].values())
    pref = res["model_preference"]
    assert set(pref) == set(SEL.CONDITIONS)
    assert pref["C_far"]["share_b"]["estimate"] > 0.85  # planted
    assert 0.3 < pref["C_ctx"]["share_b"]["estimate"] < 0.7
    assert set(pref["C_near"]["by_role"]) == set(SEL.ROLES)
    assert set(res["agreement"]["leave_one_rater_out"]) == set(PIDS)
    # a condition with no real agreement must not be marked interpretable
    assert pref["C_ctx"]["agreement_sufficient_provisional"] is False
    assert pref["C_far"]["agreement_sufficient_provisional"] is True
    assert "alpha" in A.render_report(res).lower() and "EXPLORATORY" in A.render_report(res)


def test_partial_completion_and_one_missing_evaluator_are_handled(world):
    _, key = world
    rng = np.random.default_rng(11)
    resp = _responses(key, rng, completion=0.5)[:2]
    res = A.analyse(resp, key, CFG)
    assert res["n_raters"] == 2
    assert all(abs(v["completion"] - 0.5) < 0.02 for v in res["completion_by_rater"].values())
    assert res["feasibility_reading"]["all_raters_complete_ge_80pct"] is False


def test_all_cannot_judge_does_not_crash(world):
    _, key = world
    resp = _responses(key, np.random.default_rng(12), p_cj=1.0)
    res = A.analyse(resp, key, CFG)
    assert res["items_usable_for_model_agreement"] == 0
    assert res["model_preference"]["C_far"]["share_b"]["estimate"] is None
    assert np.isnan(res["agreement"]["overall"]["alpha"])
    A.render_report(res)


def test_public_aggregates_contain_no_identifiers(e2e):
    key, resp, res = e2e
    text = json.dumps(A.public_aggregates(res))
    for pid in PIDS:
        assert pid not in text
    for lab in key["labels"].values():
        assert lab["name"] not in text and lab["team"] not in text
    for iid in key["items"]:
        assert f'"{iid}"' not in text


def test_leave_one_rater_out_exposes_a_deviant_rater(world):
    _, key = world
    rng = np.random.default_rng(13)
    truth = {iid: bool(rng.random() < 0.5) for iid in key["items"]}
    p = {"C_far": 0.5, "C_ctx": 0.5, "C_near": 0.5}
    good = [
        SY.synthesise_response(key, pid, p, 0.05, rng, truth=truth, p_agree=0.95)
        for pid in ("P01", "P02")
    ]
    bad = SY.synthesise_response(key, "P03", p, 0.05, rng, truth=truth, p_agree=0.5)
    res = A.analyse([*good, bad], key, CFG)
    loo = res["agreement"]["leave_one_rater_out"]
    assert loo["P03"] > loo["P01"] and loo["P03"] > loo["P02"]
    assert loo["P03"] > 0.6  # the two agreeing raters alone


# ------------------------------------------------------------------------------ app and templates
def _script_blocks(html):
    import re

    return [m for m in re.findall(r"<script(?: [^>]*)?>(.*?)</script>", html, flags=re.S)]


def test_app_builder_embeds_data_and_has_no_network_calls():
    from fpdna.app import TEMPLATE, build_html, synthetic_app_data

    data = synthetic_app_data()
    html = build_html(data)
    assert "__APP_DATA__" not in html and "Demo Player 0" in html
    src = TEMPLATE.read_text(encoding="utf-8")
    for bad in ("fetch(", "XMLHttpRequest", "WebSocket", "http://", "https://", "<script src"):
        assert bad not in src, bad
    assert "connect-src 'none'" in src
    payload = _script_blocks(html)[0].replace("<" + chr(92) + "/", "</")
    assert json.loads(payload)["players"][0]["id"] == "s0"


def test_app_shows_no_score_and_all_caveats_in_the_template():
    from fpdna.app import TEMPLATE

    src = TEMPLATE.read_text(encoding="utf-8").lower()
    for must in ("não foi confirmado", "estilo de jogo não é qualidade", "wp8", "wp9"):
        assert must in src
    for forbidden in ("pontuação de habilidade:", "melhor substituto", "recomendamos contratar"):
        assert forbidden not in src


def test_synthetic_app_data_is_consistent():
    from fpdna.app import synthetic_app_data

    d = synthetic_app_data(40)
    n = len(d["players"])
    assert len(d["z"]) == n and len(d["order"]) == n and len(d["rand_d2"]) == n
    for i, o in enumerate(d["order"]):
        assert i not in o
        assert all(d["players"][j]["r"] == d["players"][i]["r"] for j in o)
        assert all(d["players"][j]["t"] != d["players"][i]["t"] for j in o)
        assert d["dist"][i] == sorted(d["dist"][i])


def test_html_scripts_parse_with_node_when_available(tmp_path):
    import shutil
    import subprocess

    node = shutil.which("node")
    if node is None:
        pytest.skip("node not installed")
    for name, html in (
        ("q", Q.TEMPLATE.read_text(encoding="utf-8")),
        ("a", __import__("fpdna.app", fromlist=["TEMPLATE"]).TEMPLATE.read_text(encoding="utf-8")),
    ):
        js = [b for b in _script_blocks(html) if "use strict" in b][0]
        f = tmp_path / f"{name}.js"
        f.write_text(js, encoding="utf-8")
        r = subprocess.run([node, "--check", str(f)], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr


def test_repeat_exposure_diagnostic_present(e2e):
    _, _, res = e2e
    occ = res["repeat_exposure_diagnostic"]["by_occurrence"]
    assert set(occ) == {"1", "2", "3"}
    assert "repeat" in A.render_report(res).lower()


# ------------------------------------------------------------------------------ integrity safeguard
def _shared_familiarity(key, responses):
    """Give every rater the same player -> familiarity map (as copied or generated files would)."""
    out = copy.deepcopy(responses)
    for obj in out:
        plan = {p["item_id"]: p for p in key["plans"][obj["participant"]]}
        for item_id, a in obj["answers"].items():
            it, step = key["items"][item_id], plan[item_id]
            left, right = (it["b"], it["c"]) if step["b_left"] else (it["c"], it["b"])
            a["familiarity"] = {
                n: 2 + SEL.hkey(1, c) % 2
                for n, c in (("a", it["query"]), ("left", left), ("right", right))
            }
        obj["checksum"] = A.fnv1a(A.canonical(obj["item_order"], obj["answers"]))
    return out


def test_integrity_flag_for_identical_familiarity_only(world):
    _, key = world
    resp = _responses(key, np.random.default_rng(21))
    assert A.integrity_flags(resp, key)["flags"] == []
    assert A.integrity_flags(_shared_familiarity(key, resp), key)["flags"]


@pytest.mark.parametrize(
    "extra, copied, ok",
    [
        ([], False, True),
        (["--public"], False, False),
        (["--public", "--provenance", "confirmed"], True, False),
        (["--provenance", "confirmed"], True, True),
    ],
)
def test_cli_marks_provisional_and_refuses_doubtful_public(tmp_path, world, extra, copied, ok):
    import subprocess
    import sys
    from pathlib import Path

    _, key = world
    resp = _responses(key, np.random.default_rng(22))
    if copied:
        resp = _shared_familiarity(key, resp)
    for r in resp:
        r.pop("SYNTHETIC")  # as a file with no self-declared synthetic marker
    (tmp_path / "key.json").write_text(json.dumps(key), encoding="utf-8")
    files = []
    for r in resp:
        f = tmp_path / f"{r['participant']}.json"
        f.write_text(json.dumps(r), encoding="utf-8")
        files.append(str(f))
    script = Path(__file__).resolve().parents[1] / "scripts" / "wp10_analyse.py"
    run = subprocess.run(
        [
            sys.executable,
            str(script),
            "--responses",
            *files,
            "--key",
            str(tmp_path / "key.json"),
            "--out",
            str(tmp_path / "out"),
            *extra,
        ],
        capture_output=True,
        text=True,
    )
    assert (run.returncode == 0) is ok, run.stdout + run.stderr
    if ok:
        res = json.loads((tmp_path / "out" / "results_LOCAL.json").read_text(encoding="utf-8"))
        attested = "confirmed" in extra
        assert res["evidence_status"].startswith(
            "EXPLORATORY; PROVENANCE ATTESTED" if attested else "PROVISIONAL"
        )
        assert len(res["input_sha256"]) == 3


def test_leave_one_rater_out_share_exists_when_every_rater_is_required(world):
    """configs/wp10_config.json asks for 3 ratings per item; with one rater removed only 2 exist."""
    _, key = world
    resp = _responses(key, np.random.default_rng(23), p_cj=0.0)
    cfg = {"analysis": {**CFG["analysis"], "min_ratings_per_item_for_model_agreement": 3}}
    res = A.analyse(resp, key, cfg)
    for cond in SEL.CONDITIONS:
        loo = res["model_preference"][cond]["leave_one_rater_out_share_b"]
        assert all(v is not None for v in loo.values())
