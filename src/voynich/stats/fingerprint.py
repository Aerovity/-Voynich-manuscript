"""Text fingerprint used to judge whether a planted cipher looks like the manuscript (task W2-a).

The target fingerprint of FIT and the per-component scale (bifolio-bootstrap SD on FIT) are stored in
``experiments/W2-a/fit_fingerprint.json`` (made by ``experiments/W2-a/run_reference_check.py``).
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

from voynich.stats import core

__all__ = ["COMPONENTS", "fingerprint", "fingerprint_distance"]

COMPONENTS = ("h1", "h2", "len_mean", "len_sd", "types_5k", "types_10k", "types_15k", "hapax_15k",
              "order_share", "edge_coupling", "repeat3")


def fingerprint(lines: core.Lines, view: Any = "composite", shuffles: int = 50, seed: int = core.SEED) -> dict:
    """Fingerprint of token lines.

    h1, h2: ``glyph_entropies(convention="published")`` (one stream, no separators/line ends);
    len_mean, len_sd: token length in glyphs; types_5k/10k/15k: distinct types among the first 5k/10k/15k
    tokens in reading order (NaN if shorter); hapax_15k: hapax share of types among the first 15k tokens;
    order_share: ``token_order_share`` (cap 2000); edge_coupling: excess bits of ``edge_coupling``;
    repeat3: share of tokens equal to one of the two previous tokens of the same line."""
    lines = [list(l) for l in lines if l]
    flat = [t for l in lines for t in l]
    h1, h2 = core.glyph_entropies(lines, view, "published")
    tl = core.token_length_distribution(lines, view)
    t5, t10, t15 = core.type_token_curve(lines, [5000, 10000, 15000])
    hap15 = core.hapax_share([flat[:15000]]) if len(flat) >= 15000 else float("nan")
    return {
        "h1": h1, "h2": h2, "len_mean": tl["mean"], "len_sd": tl["sd"],
        "types_5k": t5, "types_10k": t10, "types_15k": t15, "hapax_15k": hap15,
        "order_share": core.token_order_share(lines, 2000, shuffles, seed)["share"],
        "edge_coupling": core.edge_coupling(lines, view, shuffles, seed)["excess_bits"],
        "repeat3": core.repeat_share(lines, 3),
    }


def fingerprint_distance(fp: Mapping[str, float], target_fp: Mapping[str, float], scale: Mapping[str, float],
                         components: tuple[str, ...] = COMPONENTS) -> dict:
    """Standardised distance: z_k = (fp_k - target_k) / scale_k for each component with finite values
    and positive scale; returns {"distance": sqrt(mean z^2) (RMS z), "max_abs_z", "z": {...}, "n"}.
    RMS rather than a sum so the value does not grow with the number of usable components."""
    z = {}
    for k in components:
        a, b, s = fp.get(k), target_fp.get(k), scale.get(k)
        if a is None or b is None or s is None:
            continue
        if not all(math.isfinite(v) for v in (a, b, s)) or s <= 0:
            continue
        z[k] = (a - b) / s
    if not z:
        return {"distance": float("nan"), "max_abs_z": float("nan"), "z": {}, "n": 0}
    return {"distance": math.sqrt(sum(v * v for v in z.values()) / len(z)),
            "max_abs_z": max(abs(v) for v in z.values()), "z": z, "n": len(z)}
