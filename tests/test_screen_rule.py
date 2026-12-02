"""Tests of the A3 screening rule on synthetic tables (no real results are read)."""
from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from voynich.harness import screen_rule as sr

ROOT = Path(__file__).resolve().parents[1]
MODELS = [("latin", "latin", True, "romance"), ("italian", "italian", True, "romance"),
          ("german", "german", True, "german"), ("hebrew", "hebrew", True, "hebrew"),
          ("arabic", "arabic", True, "arabic"), ("greek", "greek", True, "greek"),
          ("latin-novowel", "latin", True, "romance"), ("english", "english", False, "english")]
SCHEMES = [f"s{i}" for i in range(6)]
TEXTS = [sr.MS_TEXT] + list(sr.NULL_NAMES) + list(sr.PLANT_NAMES)


def design():
    cells = {"models": [{"model": m, "lang": l, "eligible": e, "group": g} for m, l, e, g in MODELS],
             "cells": [{"a3_scheme": s, "model": m[0]} for s in SCHEMES for m in MODELS]}
    return sr.Design.from_cells_json(cells)


def table(boosts=None, drop=(), texts=TEXTS, seed=408):
    return sr.Table.from_rows(sr.synthetic_rows(design(), texts, boosts, seed=seed, drop=drop))


def rows_of(res, text):
    return {r["a3_scheme"]: r for r in res["rows"][text]}


def test_plant_info():
    assert sr.plant_info("plant_naibbe_latin_s409") == ("naibbe", "latin")
    assert sr.plant_info("plant_homophonic_italian") == ("homophonic", "italian")
    assert sr.text_kind("null_token_bag_r1") == "null"


def test_planted_excess_and_specificity_detected():
    b = {(sr.MS_TEXT, "s0", "latin"): 0.5,                                   # specific -> pass
         **{(sr.MS_TEXT, "s1", m[0]): 0.5 for m in MODELS}}                  # all languages -> no specificity
    res = sr.analyse({0: table(b)}, design())
    r = rows_of(res, sr.MS_TEXT)
    assert r["s0"]["pass"] and r["s0"]["L_star"] == "latin"
    assert r["s0"]["null_excess"] > 0.35 and r["s0"]["language_specificity"] > 0.35
    assert r["s1"]["pass_null"] and not r["s1"]["pass_spec"] and not r["s1"]["pass"]
    assert res["ms_n_pass_fold0"] == 1 and res["ms_pass_fold0"] == ["s0"]
    assert res["stability_list"][0]["a3_scheme"] in ("s0", "s1")
    assert res["completeness"][0]["verdict_allowed"]


def test_reference_model_never_best_but_in_median():
    b = {(sr.MS_TEXT, "s2", "english"): 1.0}
    res = sr.analyse({0: table(b)}, design())
    r = rows_of(res, sr.MS_TEXT)["s2"]
    assert r["L_star"] != "english" and not r["pass"]
    # english (another group) is inside the median of other groups: median shifts, not G
    assert math.isfinite(r["other_group_median"])


def test_null_leave_one_out_counts():
    n0 = sr.NULL_NAMES[0]
    b = {(n0, "s3", "greek"): 0.5, (sr.MS_TEXT, "s3", "greek"): 0.5}
    res = sr.analyse({0: table(b)}, design())
    assert res["null_loo_n_pass"][n0] == 1                       # max over the other 9 nulls
    assert all(v == 0 for k, v in res["null_loo_n_pass"].items() if k != n0)
    assert res["null_loo_max"] == 1
    r = rows_of(res, sr.MS_TEXT)["s3"]                            # ms max includes n0
    assert r["n_nulls_used"] == 10 and not r["pass_null"]
    assert rows_of(res, n0)["s3"]["n_nulls_used"] == 9


def test_missing_cells_refused_and_reported():
    d = design()
    keys = [(sr.MS_TEXT, s, m) for s in SCHEMES for m in d.models]
    n_drop = math.ceil(0.03 * len(keys))
    res = sr.analyse({0: table(drop=keys[:n_drop])}, d)
    c = res["completeness"][0]
    assert c["per_text"][sr.MS_TEXT]["missing"] == n_drop
    assert not c["verdict_allowed"] and res["verdict"]["verdict"] == "refused"
    # pooled nulls: 3 percent missing -> refused; 1 percent -> allowed
    nk = [(n, s, m) for n in sr.NULL_NAMES for s in SCHEMES for m in d.models]
    assert sr.analyse({0: table(drop=nk[::30])}, d)["verdict"]["verdict"] == "refused"
    assert sr.analyse({0: table(drop=nk[::150])}, d)["verdict"]["verdict"] != "refused"


def test_failed_cells_count_as_missing():
    rows = sr.synthetic_rows(design(), TEXTS)
    for r in rows[:5]:
        r["gain"] = float("nan")
    t = sr.Table.from_rows(rows)
    assert sr.missing_cells(t, design(), rows[0]["text"])["failed"] == 5


def test_plants_restricted_to_true_group():
    p_ok, p_wrong = "plant_homophonic_latin", "plant_verbose_italian"
    b = {(p_ok, "s0", "italian"): 0.6,                  # true group romance -> pass
         (p_wrong, "s0", "hebrew"): 0.6,                # best overall is hebrew -> fail
         (p_wrong, "s0", "latin"): 0.3}                 # restricted best passes alone, but not overall
    res = sr.analyse({0: table(b)}, design())
    ok = rows_of(res, p_ok)["s0"]
    wr = rows_of(res, p_wrong)["s0"]
    assert ok["pass"] and ok["L_star"] == "italian" and ok["L_any_in_true_group"]
    assert wr["L_star"] == "latin" and wr["L_any"] == "hebrew"
    assert wr["pass_restricted_only"] and not wr["pass"]
    assert res["power"]["homophonic"]["within_reach"]
    assert not res["power"]["verbose"]["within_reach"]


def test_verdicts_and_accuracy():
    d = design()
    p = "plant_homophonic_latin"
    # no ms pass, a plant passes -> killed (pass rule only)
    res = sr.analyse({0: table({(p, "s0", "latin"): 0.6})}, d)
    assert res["verdict"]["verdict"] == "killed" and res["verdict"]["limited_to_families"] == ["homophonic"]
    # accuracy below 50 percent -> no family within reach -> no_power
    res = sr.analyse({0: table({(p, "s0", "latin"): 0.6})}, d, accuracy=lambda t, s: 0.2)
    assert res["verdict"]["verdict"] == "no_power"
    res = sr.analyse({0: table({(p, "s0", "latin"): 0.6})}, d, accuracy=lambda t, s: 0.8)
    assert res["verdict"]["verdict"] == "killed"
    # ms passes too -> candidates, pending stability
    res = sr.analyse({0: table({(p, "s0", "latin"): 0.6, (sr.MS_TEXT, "s4", "latin"): 0.6})}, d)
    assert res["verdict"]["verdict"] == "candidates" and "stability" in res["verdict"]["next"]


@pytest.mark.parametrize("pass_folds,stable", [((0, 1, 2, 3), True), ((1, 2, 3, 4), True),
                                               ((0, 1, 2), False)])
def test_stability_multi_fold(pass_folds, stable):
    d = design()
    p = "plant_homophonic_latin"
    small = [sr.MS_TEXT] + list(sr.NULL_NAMES)
    tabs = {}
    for k in range(5):
        b = {(sr.MS_TEXT, "s5", "latin"): (0.6 if k in pass_folds else 0.0)}
        if k == 0:
            b[(sr.MS_TEXT, "s5", "latin")] = max(b[(sr.MS_TEXT, "s5", "latin")], 0.09)  # top of list
            b[(p, "s0", "latin")] = 0.6
            tabs[0] = table(b, seed=408)
        else:
            tabs[k] = table(b, texts=small, seed=408 + k)
    res = sr.analyse(tabs, d)
    st = res["stability"]["s5"]
    assert st["folds_passed"] == sorted(pass_folds)
    assert st["stable"] is stable
    assert res["verdict"]["verdict"] == ("candidates" if stable else "killed")
    if stable:
        assert res["verdict"]["next"] == "validation" and res["verdict"]["to_validation"] == ["s5"]


def test_real_cells_json_design():
    p = ROOT / "experiments" / "A3" / "cells.json"
    if not p.exists():
        pytest.skip("cells.json absent")
    d = sr.Design.from_cells_json(json.loads(p.read_text(encoding="utf-8")))
    assert len(d.schemes) == 72 and len(d.models) == 15 and d.n_cells() == 1080
    assert d.lang_group["latin"] == d.lang_group["italian"] == "romance"
    assert not d.eligible["english"]
