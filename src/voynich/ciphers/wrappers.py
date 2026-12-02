"""Family 6: wrappers that compose with any registered family.

keyswitch   K independent keys of one inner family; the active key per line comes from a rule of
            :mod:`switching` (``line_cycle``, ``line_hash``, ``unit_cycle``, ``unit_hash``; pass ``units=`` with a
            page or section label per line for the unit rules). Lines with the same key are encoded together in
            their original order, so stateful inner families stay consistent between encode and decode.

positional  different alphabets by position, applied to the inner ciphertext: every glyph of a line-initial
            token goes through permutation pi_init, then the last glyph of every token through pi_final.
            Each permutation moves ``n_*_variants`` glyphs (a random cycle over a random subset of the inventory
            U = inner glyphs + ``extra_glyphs``; extra, variant-only glyphs are always in the subset, so they occur
            only in those positions, like final or initial letter forms). Bijective, so decodability and
            lossiness are those of the inner family.
"""

from __future__ import annotations

import math

from .base import (
    CipherError,
    CipherFamily,
    Key,
    Lines,
    get_family,
    glyphset,
    join,
    log2_comb,
    log2_factorial,
    register,
)
from .switching import LINE_RULES, line_keys, rule_bits, subset


def _inner_glyphs(inner: CipherFamily, inner_params: dict) -> list[str]:
    return list(inner.params(**inner_params)["glyphs"])


@register
class KeySwitch(CipherFamily):
    name = "keyswitch"
    RECOVERABLE = "as the inner family"
    KEY_BITS_FORMULA = "sum_k inner.key_bits(key_k) + 32 if a hash rule is used"
    N_FREE_PARAMS_FORMULA = "K * inner.n_free_params"
    SHAPING = ("inner_params", "n_keys", "switch")
    DEFAULTS = {"inner": "mono", "inner_params": {}, "n_keys": 2, "switch": "line_cycle"}

    def _make_key(self, rng, p):
        if p["switch"] not in LINE_RULES:
            raise CipherError(f"unknown switch {p['switch']!r}")
        inner = get_family(p["inner"])
        keys = [inner.random_key(rng, **p["inner_params"]).to_dict() for _ in range(int(p["n_keys"]))]
        return {"keys": keys, "salt": int(rng.integers(2**31))}

    def _inner(self, key):
        return get_family(key.params["inner"]), [Key.from_dict(k) for k in key.data["keys"]]

    def glyphs(self, key):
        inner, ks = self._inner(key)
        return inner.glyphs(ks[0])

    def decodable(self, key):
        inner, ks = self._inner(key)
        return all(inner.decodable(k) for k in ks)

    def lossy(self, key):
        inner, ks = self._inner(key)
        return any(inner.lossy(k) for k in ks)

    def _apply(self, lines, key, units, fn):
        p = key.params
        inner, ks = self._inner(key)
        kl = line_keys(len(lines), p["switch"], int(p["n_keys"]), key.data["salt"], units)
        out: Lines = [[] for _ in lines]
        for k in range(len(ks)):
            idx = [i for i, x in enumerate(kl) if x == k]
            if not idx:
                continue
            res = fn(inner, [lines[i] for i in idx], ks[k], subset(units, idx))
            for i, r in zip(idx, res):
                out[i] = r
        return out

    def encode(self, lines, key, rng, *, units=None):
        self._check(key)
        return self._apply(lines, key, units, lambda f, L, k, u: f.encode(L, k, rng, units=u))

    def decode(self, lines, key, *, units=None):
        self._check(key)
        return self._apply(lines, key, units, lambda f, L, k, u: f.decode(L, k, units=u))

    def recoverable(self, lines, key):
        inner, ks = self._inner(key)
        if key.params["switch"] in ("unit_cycle", "unit_hash"):
            # recoverable() of the families implemented here does not depend on the key's table contents
            return inner.recoverable(lines, ks[0])
        return self._apply(lines, key, None, lambda f, L, k, u: f.recoverable(L, k))

    def key_bits(self, key):
        inner, ks = self._inner(key)
        return sum(inner.key_bits(k) for k in ks) + rule_bits(key.params["switch"])

    def n_free_params(self, **params):
        p = self.params(**params)
        return int(p["n_keys"]) * get_family(p["inner"]).n_free_params(**p["inner_params"])


@register
class Positional(CipherFamily):
    name = "positional"
    RECOVERABLE = "as the inner family"
    KEY_BITS_FORMULA = (
        "inner.key_bits + sum over the two maps of [log2 C(|U|-e, n-e) + log2((n-1)!)], e = #extra glyphs"
    )
    N_FREE_PARAMS_FORMULA = "inner.n_free_params + n_initial_variants + n_final_variants"
    SHAPING = ("inner_params", "n_initial_variants", "n_final_variants", "extra_glyphs")
    DEFAULTS = {
        "inner": "mono",
        "inner_params": {},
        "n_initial_variants": 6,
        "n_final_variants": 6,
        "extra_glyphs": [],
    }

    def _universe(self, p) -> list[str]:
        U = _inner_glyphs(get_family(p["inner"]), p["inner_params"]) + list(p["extra_glyphs"])
        glyphset(U)
        return U

    def _make_key(self, rng, p):
        inner = get_family(p["inner"])
        U = self._universe(p)
        E = list(p["extra_glyphs"])
        base = U[: len(U) - len(E)]
        maps = {}
        for name, n in (("init", int(p["n_initial_variants"])), ("final", int(p["n_final_variants"]))):
            if n == 0:
                maps[name] = {}
                continue
            if n < max(2, len(E)) or n > len(U):
                raise CipherError(f"n_{name}_variants must be in [max(2, #extra), |U|], got {n}")
            pick = E + [base[int(i)] for i in rng.choice(len(base), size=n - len(E), replace=False)]
            cyc = [pick[int(i)] for i in rng.permutation(len(pick))]
            maps[name] = {cyc[i]: cyc[(i + 1) % len(cyc)] for i in range(len(cyc))}
        return {"inner_key": inner.random_key(rng, **p["inner_params"]).to_dict(), **maps}

    def _inner(self, key):
        return get_family(key.params["inner"]), Key.from_dict(key.data["inner_key"])

    def glyphs(self, key):
        return self._universe(key.params)

    def decodable(self, key):
        f, k = self._inner(key)
        return f.decodable(k)

    def lossy(self, key):
        f, k = self._inner(key)
        return f.lossy(k)

    def recoverable(self, lines, key):
        f, k = self._inner(key)
        return f.recoverable(lines, k)

    def _remap(self, lines, key, init, final, inverse):
        gs = glyphset(self._universe(key.params))
        out: Lines = []
        for line in lines:
            new = []
            for j, t in enumerate(line):
                gl = gs.parse(t)
                if inverse:
                    if gl:
                        gl[-1] = final.get(gl[-1], gl[-1])
                    if j == 0:
                        gl = [init.get(g, g) for g in gl]
                else:
                    if j == 0:
                        gl = [init.get(g, g) for g in gl]
                    if gl:
                        gl[-1] = final.get(gl[-1], gl[-1])
                new.append(join(gl))
            out.append(new)
        return out

    def encode(self, lines, key, rng, *, units=None):
        self._check(key)
        f, k = self._inner(key)
        return self._remap(f.encode(lines, k, rng, units=units), key, key.data["init"], key.data["final"], False)

    def decode(self, lines, key, *, units=None):
        self._check(key)
        f, k = self._inner(key)
        inv_i = {v: u for u, v in key.data["init"].items()}
        inv_f = {v: u for u, v in key.data["final"].items()}
        return f.decode(self._remap(lines, key, inv_i, inv_f, True), k, units=units)

    def key_bits(self, key):
        f, k = self._inner(key)
        U = self._universe(key.params)
        e = len(key.params["extra_glyphs"])
        bits = f.key_bits(k)
        for name in ("init", "final"):
            n = len(key.data[name])
            if n:
                bits += log2_comb(len(U) - e, n - e) + log2_factorial(n - 1)
        return bits

    def n_free_params(self, **params):
        p = self.params(**params)
        return (
            get_family(p["inner"]).n_free_params(**p["inner_params"])
            + int(p["n_initial_variants"])
            + int(p["n_final_variants"])
        )
