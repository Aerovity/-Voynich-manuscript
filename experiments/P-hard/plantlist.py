"""P-hard plant list: (name, language, cfg). Knobs one at a time, then the manuscript-matched combinations
chosen from the Latin hapax/types grid (grid_latin.log, runs/grid_latin.json) BEFORE any A5/A4b run."""


def zipf(n, s, top=1000):
    return {f"t{i:02d}": max(1, round(top / (i + 1) ** s)) for i in range(n)}


P = "plant_naibbe_hard"
KNOBS = {
    "t12": {"n_tables": 12},                                   # (a) more homophones, skewed deck
    "t24": {"n_tables": 24},
    "flat": {"n_tables": 6, "flat": True},                     # (b) uniform table usage
    "n01": {"n_tables": 6, "noise": 0.01},                     # (c) copying noise
    "n02": {"n_tables": 6, "noise": 0.02},
    "n05": {"n_tables": 6, "noise": 0.05},
    "tail": {"n_tables": 6, "tail": 0.25, "tail_pool": 200},   # (d) rare whole-word tail
    # together: many tables with a Zipf deck (head concentrated, long rare tail of tables), +/- noise
    "m1": {"n_tables": 48, "deck": zipf(48, 1.8)},
    "m2": {"n_tables": 48, "deck": zipf(48, 2.0), "noise": 0.05},
}
PLANTLIST = [(f"{P}_latin_{k}", "latin", v) for k, v in KNOBS.items()]
PLANTLIST += [(f"{P}_italian_{k}", "italian", KNOBS[k]) for k in ("t12", "n05", "m1", "m2")]
