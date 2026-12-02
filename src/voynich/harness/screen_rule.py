"""A3 screening rule (prereg/A3.yaml), as pure functions on a table of cell results.

Input rows (one dict per (text, cell)): text, cell_id, a3_scheme, model, group, eligible, gain
(or J_uni and J), gap_to_ngram, nativeness, key_bits, n_units, n_heldout_units, ...

Readings of the prereg wording that the PI must confirm are marked "READING" below and are listed in
``READINGS`` (written into every summary).

Never prints or judges decoded text; works on scores only.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from statistics import median
from typing import Callable, Iterable, Mapping, Sequence

THRESHOLD = 0.10          # bits per unit, both inequalities
MAX_MISSING_SHARE = 0.02  # refuse a verdict above this share of missing/failed ms_fit or null cells
N_CELLS = 1080
STABILITY_TOP = 20
STABILITY_MIN_FOLDS = 4
STABILITY_N_FOLDS = 5
N_CONFIRM = 5
ACCURACY_REACH = 0.50
MS_TEXT = "ms_fit"

READINGS = [
    "R1 L* = argmax of G over eligible models (english, english-novowel excluded); ties broken by the "
    "model order of cells.json.",
    "R2 language_specificity: median over ALL models (eligible and reference, incl. english and the "
    "vowel-less variants) whose group differs from the group of L*.",
    "R3 plants: L* is the best model inside the true language's group (romance for latin and italian); "
    "pass additionally requires that the best eligible model over all groups is in that group "
    "(i.e. the unrestricted L* lies in the true group). Both flags are reported.",
    "R4 a null treated as text: its own L* over eligible models, no group restriction; max over the "
    "other 9 nulls. ms_fit and plants: max over all 10 nulls. Nulls whose cell at L* is missing are "
    "left out of the max (counted in missing_nulls_at_Lstar).",
    "R5 missing threshold: verdict refused if > 2 percent of ms_fit cells OR > 2 percent of the pooled "
    "null cells (10 texts) are missing/failed (non-finite gain or error field) in a fold's expected set.",
    "R6 stability: only the 20 schemes with the largest fold-0 ms_fit null_excess are eligible; a scheme "
    "is stable when it passes on >= 4 of the 5 folds (fold 0 included). Plants and the leave-one-null-out "
    "counts use fold 0 only. R6b: a top-20 scheme that fails fold 0 but passes folds 1-4 counts as "
    "stable (4 of 5). In folds 1-4 the nulls are those present in that fold's table; missing-cell "
    "accounting there covers only the 20 re-run schemes x 15 models for ms_fit and nulls.",
    "R7 verdict: killed = no ms_fit scheme passes (fold-0 screening, or stability when folds 1-4 given) "
    "and >= 1 plant family is within reach; no_power = no family within reach (takes precedence); "
    "otherwise candidates (<= 5 by largest fold-0 null_excess) go to validation.",
    "R8 power: a family is within reach when one of its plants passes and the best passing key "
    "(= passing scheme with the largest null_excess) decodes >= 50 percent of tokens. Without "
    "--plant-accuracy the accuracy part is not checked and power is by the pass rule alone.",
    "R9 flexibility for the top ms_fit scheme (largest null_excess): log2(1080) + key_bits at L* "
    "against gain x n_heldout_units at L*.",
]


# ----------------------------------------------------------------------------------------- texts
def text_kind(text: str) -> str:
    if text == MS_TEXT:
        return "ms"
    if text.startswith("null_"):
        return "null"
    if text.startswith("plant_"):
        return "plant"
    return "other"


_PLANT_RE = re.compile(r"^plant_(?P<family>[a-z]+)_(?P<language>[a-z_]+?)(?:_s\d+)?$")


def plant_info(text: str) -> tuple[str, str]:
    """('homophonic', 'latin') from 'plant_homophonic_latin' or 'plant_naibbe_latin_s409'."""
    m = _PLANT_RE.match(text)
    if not m:
        raise ValueError(f"not a plant text name: {text}")
    return m.group("family"), m.group("language")


# ----------------------------------------------------------------------------------------- table
def row_gain(row: Mapping) -> float:
    """Gain of a row, NaN if failed."""
    if row.get("error"):
        return math.nan
    g = row.get("gain")
    if g is None and row.get("J_uni") is not None and row.get("J") is not None:
        g = float(row["J_uni"]) - float(row["J"])
    try:
        g = float(g)
    except (TypeError, ValueError):
        return math.nan
    return g if math.isfinite(g) else math.nan


@dataclass
class Table:
    """Cell results of one fold, indexed by (text, a3_scheme, model)."""
    rows: dict = field(default_factory=dict)       # (text, scheme, model) -> row
    duplicates: int = 0

    @classmethod
    def from_rows(cls, rows: Iterable[Mapping]) -> "Table":
        t = cls()
        for r in rows:
            k = (r["text"], r["a3_scheme"], r["model"])
            if k in t.rows:
                t.duplicates += 1   # first row kept
                continue
            t.rows[k] = dict(r)
        return t

    def gain(self, text: str, scheme: str, model: str) -> float:
        r = self.rows.get((text, scheme, model))
        return math.nan if r is None else row_gain(r)

    def texts(self) -> list[str]:
        return sorted({k[0] for k in self.rows})


@dataclass(frozen=True)
class Design:
    """Schemes and models from experiments/A3/cells.json."""
    schemes: tuple            # a3_scheme labels in cells.json order
    models: tuple             # model names in cells.json order
    group: Mapping            # model -> group
    eligible: Mapping         # model -> bool
    lang_group: Mapping       # language -> group (for plants)

    @classmethod
    def from_cells_json(cls, d: Mapping) -> "Design":
        schemes = tuple(dict.fromkeys(c["a3_scheme"] for c in d["cells"]))
        models = tuple(m["model"] for m in d["models"])
        group = {m["model"]: m["group"] for m in d["models"]}
        eligible = {m["model"]: bool(m["eligible"]) for m in d["models"]}
        lang_group = {}
        for m in d["models"]:
            lang_group.setdefault(m["lang"], m["group"])
        return cls(schemes, models, group, eligible, lang_group)

    def n_cells(self) -> int:
        return len(self.schemes) * len(self.models)


# ----------------------------------------------------------------------------------------- core
def _argmax(table: Table, text: str, scheme: str, models: Sequence[str]) -> tuple[str | None, float]:
    best, bg = None, -math.inf
    for m in models:                       # model order = tie-break (R1)
        g = table.gain(text, scheme, m)
        if math.isfinite(g) and g > bg:
            best, bg = m, g
    return best, (bg if best is not None else math.nan)


def scheme_row(table: Table, design: Design, text: str, scheme: str, null_texts: Sequence[str],
               threshold: float = THRESHOLD) -> dict:
    """Screening statistics of one (text, scheme)."""
    kind = text_kind(text)
    eligible = [m for m in design.models if design.eligible[m]]
    l_any, g_any = _argmax(table, text, scheme, eligible)
    true_group = None
    if kind == "plant":
        _, lang = plant_info(text)
        true_group = design.lang_group.get(lang)
        l_star, G = _argmax(table, text, scheme, [m for m in eligible if design.group[m] == true_group])
        in_true_group = l_any is not None and design.group[l_any] == true_group
    else:
        l_star, G = l_any, g_any
        in_true_group = None
    out = {"text": text, "a3_scheme": scheme, "L_star": l_star, "L_star_group": None, "G": G,
           "L_any": l_any, "L_any_in_true_group": in_true_group, "null_max": math.nan,
           "null_excess": math.nan, "other_group_median": math.nan, "language_specificity": math.nan,
           "n_nulls_used": 0, "missing_nulls_at_Lstar": 0, "pass_null": False, "pass_spec": False,
           "pass": False, "gap_to_ngram": math.nan, "nativeness": math.nan, "n_units": None,
           "n_heldout_units": None, "key_bits": math.nan, "status": "ok"}
    if l_star is None:
        out["status"] = "missing"
        return out
    out["L_star_group"] = design.group[l_star]
    others = [n for n in null_texts if n != text]          # leave-one-null-out (R4)
    ng = [table.gain(n, scheme, l_star) for n in others]
    ok = [g for g in ng if math.isfinite(g)]
    out["n_nulls_used"] = len(ok)
    out["missing_nulls_at_Lstar"] = len(ng) - len(ok)
    if ok:
        out["null_max"] = max(ok)
        out["null_excess"] = G - out["null_max"]
    og = [table.gain(text, scheme, m) for m in design.models if design.group[m] != design.group[l_star]]
    og = [g for g in og if math.isfinite(g)]
    if og:
        out["other_group_median"] = float(median(og))
        out["language_specificity"] = G - out["other_group_median"]
    out["pass_null"] = bool(math.isfinite(out["null_excess"]) and out["null_excess"] >= threshold)
    out["pass_spec"] = bool(math.isfinite(out["language_specificity"])
                            and out["language_specificity"] >= threshold)
    out["pass"] = out["pass_null"] and out["pass_spec"]
    if kind == "plant":
        out["pass_restricted_only"] = out["pass"]
        out["pass"] = out["pass"] and bool(in_true_group)  # R3
    r = table.rows[(text, scheme, l_star)]
    for k in ("gap_to_ngram", "nativeness", "key_bits"):
        try:
            out[k] = float(r.get(k)) if r.get(k) is not None else math.nan
        except (TypeError, ValueError):
            out[k] = math.nan
    out["n_units"] = r.get("n_units")
    out["n_heldout_units"] = r.get("n_heldout_units")
    return out


def screen_text(table: Table, design: Design, text: str, null_texts: Sequence[str],
                threshold: float = THRESHOLD) -> list[dict]:
    return [scheme_row(table, design, text, s, null_texts, threshold) for s in design.schemes]


def missing_cells(table: Table, design: Design, text: str, schemes: Sequence[str] | None = None) -> dict:
    """Missing (no row) and failed (row with non-finite gain / error) cells of one text."""
    schemes = design.schemes if schemes is None else schemes
    miss, fail = [], []
    for s in schemes:
        for m in design.models:
            r = table.rows.get((text, s, m))
            if r is None:
                miss.append(f"{s}__{m}")
            elif not math.isfinite(row_gain(r)):
                fail.append(f"{s}__{m}")
    n = len(schemes) * len(design.models)
    return {"expected": n, "missing": len(miss), "failed": len(fail),
            "share": (len(miss) + len(fail)) / n if n else 0.0, "missing_cells": miss[:50],
            "failed_cells": fail[:50]}


def completeness(table: Table, design: Design, texts: Sequence[str], null_texts: Sequence[str],
                 schemes: Sequence[str] | None = None, max_share: float = MAX_MISSING_SHARE) -> dict:
    per = {t: missing_cells(table, design, t, schemes) for t in texts}
    ms = per.get(MS_TEXT, {"expected": 0, "missing": 0, "failed": 0, "share": 1.0})
    exp_n = sum(per[n]["expected"] for n in null_texts if n in per)
    bad_n = sum(per[n]["missing"] + per[n]["failed"] for n in null_texts if n in per)
    null_share = bad_n / exp_n if exp_n else 1.0
    ok = ms["share"] <= max_share and null_share <= max_share and MS_TEXT in per and exp_n > 0
    return {"per_text": per, "ms_share": ms["share"], "null_share": null_share,
            "verdict_allowed": bool(ok), "max_share": max_share, "duplicates": table.duplicates}


def stability_list(ms_rows: Sequence[dict], top: int = STABILITY_TOP) -> list[str]:
    """Schemes with the largest ms_fit null_excess (NaN last; ties by scheme order)."""
    idx = [(i, r) for i, r in enumerate(ms_rows) if math.isfinite(r["null_excess"])]
    idx.sort(key=lambda t: (-t[1]["null_excess"], t[0]))
    return [r["a3_scheme"] for _, r in idx[:top]]


def stability(fold_ms_rows: Mapping[int, Sequence[dict]], top_list: Sequence[str],
              min_pass: int = STABILITY_MIN_FOLDS, n_folds: int = STABILITY_N_FOLDS) -> dict:
    """Per scheme of the top list: folds passed, folds present, stable flag (R6)."""
    out = {}
    for s in top_list:
        passed, present = [], []
        for k, rows in fold_ms_rows.items():
            r = next((x for x in rows if x["a3_scheme"] == s), None)
            if r is None or r["status"] != "ok":
                continue
            present.append(k)
            if r["pass"]:
                passed.append(k)
        out[s] = {"folds_passed": sorted(passed), "folds_present": sorted(present),
                  "stable": len(passed) >= min_pass,
                  "decidable": len(passed) >= min_pass or len(passed) + (n_folds - len(present)) < min_pass}
    return out


def flexibility(row: Mapping, n_cells: int = N_CELLS) -> dict:
    kb = row.get("key_bits")
    kb = float(kb) if kb is not None and math.isfinite(float(kb)) else math.nan
    nh = row.get("n_heldout_units")
    flex = math.log2(n_cells) + kb
    total = row["G"] * nh if nh is not None and math.isfinite(row["G"]) else math.nan
    return {"a3_scheme": row["a3_scheme"], "L_star": row["L_star"], "cell_choice_bits": math.log2(n_cells),
            "key_bits": kb, "flex_bits": flex, "gain": row["G"], "n_heldout_units": nh,
            "total_gain_bits": total, "net_bits": total - flex}


# ----------------------------------------------------------------------------------------- power
AccuracyFn = Callable[[str, str], float]   # (text_name, a3_scheme) -> share of tokens correct


def plant_power(plant_rows: Mapping[str, Sequence[dict]], accuracy: AccuracyFn | None = None,
                reach: float = ACCURACY_REACH) -> dict:
    """Per family: plants, any pass, best passing key accuracy, within_reach (R8)."""
    fam: dict = {}
    for text, rows in sorted(plant_rows.items()):
        family, lang = plant_info(text)
        passing = [r for r in rows if r["pass"]]
        best = max(passing, key=lambda r: r["null_excess"]) if passing else None
        acc = None
        if best is not None and accuracy is not None:
            acc = float(accuracy(text, best["a3_scheme"]))
        within = bool(best is not None and (accuracy is None or (acc is not None and acc >= reach)))
        f = fam.setdefault(family, {"plants": {}, "within_reach": False,
                                    "accuracy_checked": accuracy is not None})
        f["plants"][text] = {"language": lang, "n_pass": len(passing),
                             "best_scheme": best["a3_scheme"] if best else None,
                             "best_null_excess": best["null_excess"] if best else None,
                             "best_accuracy": acc, "within_reach": within}
        f["within_reach"] = f["within_reach"] or within
    return fam


def verdict(ms_pass_schemes: Sequence[str], families: Mapping, verdict_allowed: bool,
            stability_done: bool) -> dict:
    """Verdict wording of prereg/A3.yaml (R7)."""
    reach = sorted(f for f, v in families.items() if v["within_reach"])
    if not verdict_allowed:
        return {"verdict": "refused", "reason": "too many missing/failed cells", "families_within_reach": reach}
    if not reach:
        return {"verdict": "no_power", "families_within_reach": reach,
                "ms_passing": list(ms_pass_schemes)}
    if not ms_pass_schemes:
        return {"verdict": "killed", "limited_to_families": reach, "families_within_reach": reach}
    stage = "validation" if stability_done else "stability re-run on folds 1-4 (then validation)"
    return {"verdict": "candidates", "next": stage, "to_validation": list(ms_pass_schemes)[:N_CONFIRM],
            "families_within_reach": reach}


# ----------------------------------------------------------------------------------------- synthetic
NULL_NAMES = tuple([f"null_glyph_markov{s}" for s in ("", "_r1", "_r2", "_r3")]
                   + [f"null_line_shuffle{s}" for s in ("", "_r1", "_r2", "_r3")]
                   + ["null_token_bag", "null_token_bag_r1"])
PLANT_NAMES = tuple([f"plant_{f}_{l}" for f in ("homophonic", "nomenclator", "slotted", "verbose")
                     for l in ("italian", "latin")]
                    + [f"plant_naibbe_{l}{s}" for l in ("italian", "latin") for s in ("", "_s409")])


def synthetic_rows(design: Design, texts: Sequence[str], boosts: Mapping | None = None, seed: int = 408,
                   base: float = -0.3, sd: float = 0.02, drop: Iterable = ()) -> list[dict]:
    """Synthetic cell table for tests/demos: gain ~ N(base, sd) plus boosts[(text, scheme, model)].

    `drop` lists (text, scheme, model) keys to leave out. No real data involved.
    """
    import numpy as np
    rng = np.random.default_rng(seed)
    boosts = boosts or {}
    drop = set(drop)
    rows = []
    for t in texts:
        for s in design.schemes:
            for m in design.models:
                g = base + sd * float(rng.standard_normal()) + boosts.get((t, s, m), 0.0)
                if (t, s, m) in drop:
                    continue
                j_uni = 4.0
                rows.append({"text": t, "cell_id": f"{s}__{m}", "a3_scheme": s, "model": m,
                             "group": design.group[m], "eligible": design.eligible[m], "spacing": None,
                             "n_units": 30000, "n_train_units": 24000, "n_heldout_units": 6000,
                             "J": j_uni - g, "J_uni": j_uni, "J_ngram": 2.5, "gain": g,
                             "gap_to_ngram": j_uni - g - 2.5, "nativeness": 1.3, "key_bits": 400.0,
                             "seconds": 1.0, "seed": seed})
    return rows


# ----------------------------------------------------------------------------------------- driver
def analyse(fold_tables: Mapping[int, Table], design: Design, accuracy: AccuracyFn | None = None,
            threshold: float = THRESHOLD) -> dict:
    """Full analysis. fold_tables[0] must exist; other folds trigger the stability rule."""
    t0 = fold_tables[0]
    texts = t0.texts()
    nulls = sorted(t for t in texts if text_kind(t) == "null")
    plants = sorted(t for t in texts if text_kind(t) == "plant")
    rows = {t: screen_text(t0, design, t, nulls, threshold) for t in texts}
    comp0 = completeness(t0, design, [MS_TEXT] + nulls + plants if MS_TEXT in texts else texts, nulls)
    n_pass = {t: sum(r["pass"] for r in rows[t]) for t in texts}
    ms_rows = rows.get(MS_TEXT, [])
    top = stability_list(ms_rows)
    by_ne = sorted([r for r in ms_rows if r["pass"]], key=lambda r: -r["null_excess"])
    ms_pass = [r["a3_scheme"] for r in by_ne]
    folds = {0: ms_rows}
    comp = {0: comp0}
    for k, tk in sorted(fold_tables.items()):
        if k == 0:
            continue
        nk = sorted(t for t in tk.texts() if text_kind(t) == "null")
        folds[k] = [scheme_row(tk, design, MS_TEXT, s, nk, threshold) for s in top]
        comp[k] = completeness(tk, design, [MS_TEXT] + nk, nk, schemes=top)
    stab = stability(folds, top) if len(fold_tables) > 1 else None
    stability_done = stab is not None
    if stability_done:
        # R6b: a top-20 scheme passing >= 4 of 5 folds counts even if fold 0 is the failing fold;
        # order = fold-0 null_excess (top list order)
        ms_final = [s for s in top if stab[s]["stable"]]
    else:
        ms_final = ms_pass
    families = plant_power({p: rows[p] for p in plants}, accuracy)
    allowed = all(c["verdict_allowed"] for c in comp.values())
    flex = flexibility(next(r for r in ms_rows if r["a3_scheme"] == top[0])) if top else None
    null_counts = [n_pass[n] for n in nulls]
    return {
        "readings": READINGS, "threshold": threshold, "rows": rows, "n_pass": n_pass,
        "ms_n_pass_fold0": n_pass.get(MS_TEXT), "ms_pass_fold0": ms_pass,
        "null_loo_n_pass": {n: n_pass[n] for n in nulls},
        "null_loo_max": max(null_counts) if null_counts else None,
        "null_loo_mean": (sum(null_counts) / len(null_counts)) if null_counts else None,
        "plant_n_pass": {p: n_pass[p] for p in plants},
        "stability_list": [{"a3_scheme": s, "null_excess": next(r["null_excess"] for r in ms_rows
                                                                  if r["a3_scheme"] == s)} for s in top],
        "stability": stab, "ms_final_passing": ms_final, "completeness": comp,
        "flexibility_top_scheme": flex, "power": families,
        "accuracy_checked": accuracy is not None,
        "verdict": verdict(ms_final, families, allowed, stability_done),
    }
