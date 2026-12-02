"""Configurable tokeniser: :class:`IvtffFile` -> ``list[voynich.types.Page]``.

Every transliteration convention is an explicit field of :class:`TokeniseConfig`. This module
does NOT choose conventions for the project; the frozen choice lives in
``prereg/TOKENISATION.yaml`` (PI). ``TokeniseConfig()`` is the most literal reading of the file:

* certain space ``.`` and uncertain space ``,`` both separate tokens, and ``seps`` records which
  one it was (``","`` for uncertain);
* alternative reading ``[a:b]`` -> the first option (spec 6.6: the first is the most likely);
* ligature braces kept (``{ck}``), rare glyphs kept as their ``@nnn;`` code, unreadable ``?`` /
  ``???`` kept;
* drawing breaks ``<->`` / ``<~>`` act as a word separator (spec 6.6: "implies a word space"),
  recorded in ``seps`` as ``"."``;
* every locus kind, every page, loci with the ``!`` locator included.

Always removed (they are annotations, not text): in-line comments ``<!...>``, paragraph marks
``<%>`` ``<$>``, text tags ``<@X=y>``, white space and continuation joins. A comment inside a
word does not split it.

Bifolio id
----------
``Page.bifolio = f"{$Q}-{$B}"``. Spec Table 6: ``$B`` is the *bifolio number within the quire,
counted outside to inside* (1-6), so it repeats across quires and only ``quire-B`` identifies a
physical bifolio. Checked on ZL3b: every ``Q-B`` group contains pages from exactly the folios of
one sheet (e.g. ``A-1`` = f1r f1v f8r f8v; ``N-1`` = all of quire 14, the Rosettes foldout, which
is a single sheet; foldout panels such as f67r1/f67r2 share the bifolio of their folio). A page
without ``$Q`` or ``$B`` gets ``"?"`` in the missing slot.

``Page.hand`` / ``Page.currier`` / ``Page.section`` are the page-header values verbatim; ``$H=@``
(f115r in ZL3b) means the hand changes inside the page via ``<@H=2>`` / ``<@H=3>`` text tags --
the per-locus effective value is on ``IvtffLocus.tags``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from voynich.ivtff.parser import Element, IvtffFile, IvtffLocus, locus_kind, KINDS
from voynich.types import Locus, Page

__all__ = ["TokeniseConfig", "to_pages", "tokenise_locus", "TokeniseStats"]

ALL_KINDS: frozenset[str] = frozenset(KINDS)


@dataclass(frozen=True)
class TokeniseConfig:
    """All tokenisation conventions. Defaults = the most literal reading (module docstring)."""

    # ',' uncertain space: "separator" (split, seps records ","), "join" (no split: "or,y" ->
    # "ory"), "marker" (no split, comma kept inside the token: "or,y")
    uncertain_space: Literal["separator", "join", "marker"] = "separator"
    # [a:b(:c)]: "first", "second" (the second option), "drop_token" (drop every token that
    # contains an alternative reading), "keep" (keep the bracket text verbatim inside the token)
    alternative: Literal["first", "second", "drop_token", "keep"] = "first"
    # {ck}: "keep" braces, or "strip" them (-> "ck")
    ligature: Literal["keep", "strip"] = "keep"
    # @nnn;: "code" keep "@nnn;", "placeholder" one `rare_placeholder` char, "char" chr(nnn)
    # (Latin-1, one character per glyph), "drop_token"
    rare_glyph: Literal["code", "placeholder", "char", "drop_token"] = "code"
    rare_placeholder: str = "*"
    # ? and ???: "keep" or "drop_token"
    unreadable: Literal["keep", "drop_token"] = "keep"
    # <-> and <~>: "separator" (word space), "line_break" (split the locus into separate Locus
    # objects with ids "<locus_id>#1", "#2", ...), "ignore" (glue both sides together)
    breaks: Literal["separator", "line_break", "ignore"] = "separator"
    # what seps records for a break used as separator: "." (spec: implies a word space) or
    # "raw" ("-" / "~")
    break_sep: Literal[".", "raw"] = "."
    # locus kinds to include (see locus_kind)
    kinds: frozenset[str] = ALL_KINDS
    # optional explicit set of locus types (e.g. {"P0","P1"}); None = all types of `kinds`
    locus_types: frozenset[str] | None = None
    # include loci with locator "!" (text that does not exist in the MS)
    include_nonexistent: bool = True
    # interlinear files: transcriber ID to select (required when the file has several)
    transcriber: str | None = None
    # drop loci with no tokens / pages with no loci after filtering
    drop_empty_loci: bool = False
    drop_empty_pages: bool = False

    def __post_init__(self) -> None:
        checks = {
            "uncertain_space": ("separator", "join", "marker"),
            "alternative": ("first", "second", "drop_token", "keep"),
            "ligature": ("keep", "strip"),
            "rare_glyph": ("code", "placeholder", "char", "drop_token"),
            "unreadable": ("keep", "drop_token"),
            "breaks": ("separator", "line_break", "ignore"),
            "break_sep": (".", "raw"),
        }
        for name, allowed in checks.items():
            if getattr(self, name) not in allowed:
                raise ValueError(f"TokeniseConfig.{name}={getattr(self, name)!r}; allowed {allowed}")
        if not isinstance(self.kinds, frozenset):
            object.__setattr__(self, "kinds", frozenset(self.kinds))
        unknown = set(self.kinds) - ALL_KINDS
        if unknown:
            raise ValueError(f"unknown kinds {sorted(unknown)}")
        if self.locus_types is not None and not isinstance(self.locus_types, frozenset):
            object.__setattr__(self, "locus_types", frozenset(self.locus_types))
        if len(self.rare_placeholder) != 1:
            raise ValueError("rare_placeholder must be one character")


@dataclass
class TokeniseStats:
    """Counters filled by :func:`to_pages` (pass one in to inspect what was dropped)."""

    tokens_dropped: dict[str, int] = field(default_factory=dict)  # reason -> count
    empty_tokens: int = 0       # empty strings between adjacent separators / at line ends
    loci_in: int = 0
    loci_out: int = 0

    def drop(self, reason: str) -> None:
        self.tokens_dropped[reason] = self.tokens_dropped.get(reason, 0) + 1


_SEP = object()
_BREAK_LINE = object()


def _flatten(
    elems: tuple[Element, ...], cfg: TokeniseConfig, out: list, taint: set[str] | None
) -> None:
    """Append pieces to ``out``: str (text), (_SEP, sep_char), _BREAK_LINE, or ("TAINT", why)."""
    for e in elems:
        k = e.kind
        if k == "GLYPH":
            out.append(e.raw)
        elif k == "RARE":
            if cfg.rare_glyph == "code":
                out.append(e.raw)
            elif cfg.rare_glyph == "placeholder":
                out.append(cfg.rare_placeholder)
            elif cfg.rare_glyph == "char":
                out.append(chr(int(e.value)))
            else:
                out.append(e.raw)
                out.append(("TAINT", "rare_glyph"))
        elif k in ("UNREADABLE", "UNREADABLE_RUN"):
            out.append(e.raw)
            if cfg.unreadable == "drop_token":
                out.append(("TAINT", "unreadable"))
        elif k == "SPACE":
            out.append((_SEP, "."))
        elif k == "USPACE":
            if cfg.uncertain_space == "separator":
                out.append((_SEP, ","))
            elif cfg.uncertain_space == "marker":
                out.append(",")
        elif k == "BREAK":
            if cfg.breaks == "separator":
                out.append((_SEP, "." if cfg.break_sep == "." else e.value))
            elif cfg.breaks == "line_break":
                out.append(_BREAK_LINE)
        elif k == "LIGATURE":
            if cfg.ligature == "keep":
                out.append("{")
            _flatten(e.options[0], cfg, out, taint)
            if cfg.ligature == "keep":
                out.append("}")
        elif k == "ALT":
            if cfg.alternative == "keep":
                out.append(e.to_ivtff())
            elif cfg.alternative == "second":
                _flatten(e.options[1] if len(e.options) > 1 else e.options[0], cfg, out, taint)
            else:
                _flatten(e.options[0], cfg, out, taint)
                if cfg.alternative == "drop_token":
                    out.append(("TAINT", "alternative"))
        elif k in ("COMMENT", "PARA_START", "PARA_END", "TAG", "WS", "CONT"):
            continue
        else:  # UNKNOWN: the parser already warned; keep it visible, never silently drop
            out.append(e.raw)


def tokenise_locus(
    locus: IvtffLocus, cfg: TokeniseConfig, stats: TokeniseStats | None = None
) -> list[Locus]:
    """Tokenise one parsed locus. Returns one Locus, or several if ``breaks="line_break"``."""
    if stats is None:
        stats = TokeniseStats()
    pieces: list = []
    _flatten(locus.elements, cfg, pieces, None)
    segments: list[list] = [[]]
    for p in pieces:
        if p is _BREAK_LINE:
            segments.append([])
        else:
            segments[-1].append(p)
    out: list[Locus] = []
    for si, seg in enumerate(segments):
        # build (token, taints) list with separators in between
        toks: list[tuple[str, set[str]]] = [("", set())]
        seps: list[str] = []
        for p in seg:
            if isinstance(p, str):
                t, ts = toks[-1]
                toks[-1] = (t + p, ts)
            elif p[0] is _SEP:
                seps.append(p[1])
                toks.append(("", set()))
            else:  # taint
                toks[-1][1].add(p[1])
        # drop empty / tainted tokens. Rule: removing token i also removes the separator that
        # follows it (seps[i]) or, for the last token, the one that precedes it.
        keep_t: list[str] = []
        keep_s: list[str] = []
        for i, (t, ts) in enumerate(toks):
            if t == "":
                stats.empty_tokens += 1
                continue
            if ts:
                for why in sorted(ts):
                    stats.drop(why)
                continue
            keep_t.append(t)
            if i < len(seps):
                keep_s.append(seps[i])
        # the separator after the last kept token has nothing to separate
        if len(keep_s) == len(keep_t) and keep_s:
            keep_s.pop()
        lid = locus.locus_id if len(segments) == 1 else f"{locus.locus_id}#{si + 1}"
        out.append(Locus(lid, locus.locus_type, locus.unit_flag, tuple(keep_t), tuple(keep_s),
                         locus.raw))
    return out


def _bifolio(vars_: dict[str, str]) -> str:
    return f"{vars_.get('Q', '?')}-{vars_.get('B', '?')}"


def to_pages(
    ivtff: IvtffFile, config: TokeniseConfig | None = None, stats: TokeniseStats | None = None
) -> list[Page]:
    """Apply ``config`` to a parsed file and return :class:`voynich.types.Page` objects in file
    order. ``Page.bifolio = f"{Q}-{B}"`` (see module docstring). Raises ``ValueError`` for an
    interlinear file with several transcribers when ``config.transcriber`` is None."""
    cfg = config or TokeniseConfig()
    st = stats if stats is not None else TokeniseStats()
    trs = ivtff.transcribers
    if len(trs) > 1 and cfg.transcriber is None:
        raise ValueError(f"interlinear file with transcribers {trs}; set config.transcriber")
    pages: list[Page] = []
    for pg in ivtff.pages:
        loci: list[Locus] = []
        for lc in pg.loci:
            if cfg.transcriber is not None and lc.transcriber not in (None, cfg.transcriber):
                continue
            st.loci_in += 1
            if locus_kind(lc.locus_type) not in cfg.kinds:
                continue
            if cfg.locus_types is not None and lc.locus_type not in cfg.locus_types:
                continue
            if lc.unit_flag == "!" and not cfg.include_nonexistent:
                continue
            for out in tokenise_locus(lc, cfg, st):
                if cfg.drop_empty_loci and not out.tokens:
                    continue
                loci.append(out)
                st.loci_out += 1
        if cfg.drop_empty_pages and not loci:
            continue
        v = pg.variables
        pages.append(Page(
            folio=pg.folio,
            quire=v.get("Q", ""),
            bifolio=_bifolio(v),
            section=v.get("I", ""),
            currier=v.get("L"),
            hand=v.get("H"),
            loci=tuple(loci),
        ))
    return pages
