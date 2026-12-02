"""W1-e: key-switching and positional-variant wrappers compose with every base family configuration."""

from __future__ import annotations

import numpy as np
import pytest

from voynich.ciphers import Key, get_family, glyphset
from test_ciphers import ALL, EXACT, UNITS_OF, text  # noqa: E402

RULES = ["line_cycle", "line_hash", "unit_cycle", "unit_hash"]


def _wrap(name: str, wrapper: str, seed: int, **extra):
    fam_name, params = ALL[name]
    w = get_family(wrapper)
    rng = np.random.default_rng(seed)
    key = w.random_key(rng, inner=fam_name, inner_params=params, **extra)
    pt = text(seed)
    units = UNITS_OF(len(pt))
    ct = w.encode(pt, key, rng, units=units)
    return w, key, pt, ct, units


@pytest.mark.parametrize("name", sorted(ALL))
def test_keyswitch_composes(name):
    for seed, rule in enumerate(RULES):
        w, key, pt, ct, units = _wrap(name, "keyswitch", seed, n_keys=2 + seed % 2, switch=rule)
        assert Key.from_json(key.to_json()) == key
        assert w.decode(ct, key, units=units) == w.recoverable(pt, key)
        if name in EXACT:
            assert w.decodable(key) and w.decode(ct, key, units=units) == pt
        assert w.key_bits(key) > 0


@pytest.mark.parametrize("name", sorted(ALL))
def test_positional_composes(name):
    for seed in range(3):
        extra = {"extra_glyphs": ["@", "%"], "n_initial_variants": 4} if seed == 1 else {}
        w, key, pt, ct, units = _wrap(name, "positional", seed, **extra)
        assert Key.from_json(key.to_json()) == key
        assert w.decode(ct, key, units=units) == w.recoverable(pt, key)
        gs = glyphset(w.glyphs(key))
        assert all(gs.parse(t, strict=True) for l in ct for t in l)
        if seed == 1:  # variant-only glyphs appear only line-initially or token-finally
            for l in ct:
                for j, t in enumerate(l):
                    gl = gs.parse(t)
                    inner = gl[:-1] if j else []
                    assert not any(g in ("@", "%") for g in inner)


def test_keyswitch_actually_switches():
    w, key, pt, ct, units = _wrap("mono", "keyswitch", 0, n_keys=2, switch="line_cycle")
    inner = get_family("mono")
    k0 = Key.from_dict(key.data["keys"][0])
    assert inner.decode([ct[0]], k0) == [pt[0]]
    assert inner.decode([ct[1]], k0) != [pt[1]]


def test_nested_wrappers():
    w = get_family("keyswitch")
    rng = np.random.default_rng(4)
    key = w.random_key(rng, inner="positional", inner_params={"inner": "verbose"}, switch="unit_hash", n_keys=2)
    pt = text(4)
    units = UNITS_OF(len(pt))
    assert w.decode(w.encode(pt, key, rng, units=units), key, units=units) == pt
