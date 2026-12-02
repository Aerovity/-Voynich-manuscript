"""IVTFF 2.0 parser (authority: R. Zandbergen, *IVTFF Intermediate Voynich MS Transliteration
File Format*, format 2.0.1, document issue 2.0.2 of 08/07/2025 -- ``data/raw/IVTFF_format.pdf``).

``parse_ivtff(path) -> IvtffFile`` keeps everything: the file header, every page header with all
its page variables, every comment line (attached to the file or to the page it appears in),
every locus with its identifier fields, its untouched raw line(s), its source line number and a
lossless element stream of its transliterated text. Nothing is normalised here; conventions are
chosen later in :mod:`voynich.ivtff.tokenise`.

Unknown or non-conformant constructs never disappear silently: each one is appended to
``IvtffFile.warnings`` (and, inside text, kept as an ``UNKNOWN`` element so the locus still
round-trips byte for byte). ``parse_ivtff(..., strict=True)`` raises :class:`IvtffError` instead.

Page variables (spec Table 6; ``@`` = "set by text tags ``<@X=y>`` later on the page")
-----------------------------------------------------------------------------------------
======  ==========================  ===========================================================
Var     Values                      Meaning
======  ==========================  ===========================================================
``$Q``  A-T (P=16, R=18 unused)     Quire number 1-20 written as a letter (A=1 ... T=20)
``$P``  A-X                         Page number within the quire (Annex 1)
``$F``  a-f, u-z                    Folio number within the quire (missing on fRos in ZL3b)
``$B``  1-6                         Bifolio number within the quire, counted outside to inside
``$I``  A B C H P S T Z             Illustration type: A astronomical (excl. zodiac),
                                    B biological, C cosmological, H herbal, P pharmaceutical,
                                    S marginal stars only, T text only, Z zodiac
``$L``  A, B                        Currier language of the page (or text section)
``$H``  1-5, @                      Writing hand (Lisa Fagin Davis); ``@`` = set by text tags
``$C``  1-5, X, Z                   Currier's hand
``$X``  C M O S V                   Extraneous writing: C colour annotation, M month name,
                                    O other, S sequence of chars/numbers, V various
                                    (deprecated); absent = none
======  ==========================  ===========================================================

Locus identifier ``<page.num,LTt;T>``: ``L`` = locator (Table 8: ``@`` unrelated / first on page,
``+`` below previous, ``*`` start of next line at left margin, ``=`` same line after white space,
``&`` same as ``=`` along a circle, ``~`` same as ``=`` but poorly aligned, ``/`` right of and
above previous, ``!`` text that does not exist in the MS); ``Tt`` = locus type (Table 9, see
:data:`LOCUS_TYPES`); ``;T`` = optional transcriber ID (interlinear files).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

__all__ = [
    "IvtffError",
    "Element",
    "FileHeader",
    "IvtffLocus",
    "IvtffPage",
    "IvtffFile",
    "parse_ivtff",
    "parse_ivtff_text",
    "lex_text",
    "serialise_elements",
    "serialise_locus",
    "locus_kind",
    "LOCATORS",
    "LOCUS_TYPES",
    "PAGE_VARIABLES",
    "KINDS",
]


class IvtffError(ValueError):
    """Raised on a non-IVTFF file, or on any warning when parsing with ``strict=True``."""


# --------------------------------------------------------------------------------------------
# Spec tables
# --------------------------------------------------------------------------------------------
LOCATORS: dict[str, str] = {
    "@": "unrelated to previous item / first item on page",
    "+": "generally below the previous item",
    "*": "start of the line below, at the left margin (previous was not)",
    "=": "same line as previous, separated by white space",
    "&": "like '=' but along a circular line",
    "~": "like '=' but vertical alignment not very good",
    "/": "right of and above the previous locus",
    "!": "refers to text that in reality does not exist in the MS",
}

LOCUS_TYPES: dict[str, str] = {
    "P0": "paragraph: normal left-justified text",
    "P1": "paragraph text significantly away from the left margin",
    "Pb": "free-floating set of lines in a non-standard location",
    "Pc": "roughly centred line",
    "Pr": "roughly right-justified line",
    "Pt": "right-justified 'title' on the same line as the previous item",
    "L0": "label not clearly near any drawing element",
    "La": "label of an astronomical/cosmological element (not star, not zodiac)",
    "Lc": "label of a container (pharmaceutical)",
    "Lf": "label of a herb fragment (pharmaceutical)",
    "Ln": "label of a nymph (biological)",
    "Lp": "label of a large herb or plant (herbal)",
    "Ls": "label of a star",
    "Lt": "label of a tube or tub (biological)",
    "Lx": "extraneous writing (e.g. in the margin)",
    "Lz": "label of a zodiac element",
    "Ca": "circular text, anti-clockwise (one case in the MS)",
    "Cc": "circular text, clockwise",
    "Ri": "radial text, outside to inside",
    "Ro": "radial text, inside to outside",
}

PAGE_VARIABLES: dict[str, str] = {
    "Q": "quire (A-T, P and R unused)",
    "P": "page within quire (A-X)",
    "F": "folio within quire (a-f, u-z)",
    "B": "bifolio within quire, counted outside to inside (1-6)",
    "I": "illustration type (A B C H P S T Z)",
    "L": "Currier language (A, B)",
    "H": "hand, Fagin Davis (1-5, @)",
    "C": "Currier's hand (1-5, X, Z)",
    "X": "extraneous writing (C M O S V)",
}

KINDS = ("paragraph", "label", "circular", "radial", "other")
_GENERIC_KIND = {"P": "paragraph", "L": "label", "C": "circular", "R": "radial"}


def locus_kind(locus_type: str) -> str:
    """Map an IVTFF locus type (Table 9) to ``paragraph`` / ``label`` / ``circular`` /
    ``radial`` / ``other``.

    The generic type (first, upper-case letter) decides: ``P*`` paragraph text (P0 P1 Pb Pc Pr
    Pt), ``L*`` labels (L0 La Lc Lf Ln Lp Ls Lt Lx Lz -- note ``Lx`` is extraneous marginal
    writing, still generic type L), ``C*`` circular (Ca Cc), ``R*`` radial (Ri Ro). Anything
    else, including an unknown generic letter, is ``other``.
    """
    if not locus_type:
        return "other"
    return _GENERIC_KIND.get(locus_type[0], "other")


# --------------------------------------------------------------------------------------------
# Text elements
# --------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Element:
    """One lexical item of transliterated text.

    ``kind`` is one of:
      GLYPH (one alphabet character), RARE (``@nnn;`` high-ASCII code; ``value`` = the number),
      UNREADABLE (``?``), UNREADABLE_RUN (``???``), SPACE (``.``), USPACE (``,``),
      BREAK (``<->`` drawing intrusion; ``<~>`` = same, poorly aligned; ``value`` = ``-``/``~``),
      PARA_START (``<%>``), PARA_END (``<$>``), COMMENT (``<!...>``; ``value`` = text),
      TAG (``<@X=y>``; ``value`` = ``X=y``), LIGATURE (``{...}``; ``options[0]`` = contents),
      ALT (``[a:b(:c)]``; ``options`` = the alternatives, first = most likely; may be empty),
      WS (white space inside the text), CONT (continuation ``/`` line join, ``raw`` includes
      the newline), UNKNOWN (anything not defined by the spec; always also a warning).
    """

    kind: str
    raw: str
    value: str = ""
    options: tuple[tuple["Element", ...], ...] = ()

    def to_ivtff(self) -> str:
        if self.kind == "LIGATURE":
            return "{" + serialise_elements(self.options[0]) + "}"
        if self.kind == "ALT":
            return "[" + ":".join(serialise_elements(o) for o in self.options) + "]"
        return self.raw


def serialise_elements(elements: tuple[Element, ...] | list[Element]) -> str:
    return "".join(e.to_ivtff() for e in elements)


_SPECIAL = set("<>.,{}[]:@;?/")
_RARE_RE = re.compile(r"@(\d{3});")
_TAG_RE = re.compile(r"<@([A-Z])=(.)>")
_CONT_RE = re.compile(r"[ \t]*/\n/[ \t]*")


def lex_text(text: str, warn: list[str] | None = None, where: str = "") -> tuple[Element, ...]:
    """Lex transliterated text (everything after the locus identifier) into elements.

    Continuation lines must already be joined with ``\\n`` (``"... /\\n/ ..."``).
    The concatenation of ``e.to_ivtff()`` over the result always equals ``text``.
    """
    if warn is None:
        warn = []
    elems, i = _lex(text, 0, frozenset(), warn, where, depth=0)
    if i != len(text):  # pragma: no cover - _lex consumes everything at depth 0
        warn.append(f"{where}: lexer stopped at offset {i}")
        elems = elems + (Element("UNKNOWN", text[i:]),)
    return elems


def _lex(
    s: str, i: int, stop: frozenset[str], warn: list[str], where: str, depth: int
) -> tuple[tuple[Element, ...], int]:
    out: list[Element] = []
    n = len(s)
    while i < n:
        c = s[i]
        if c in stop:
            return tuple(out), i
        if c == "\n" or (c == "/" or c in " \t") and _CONT_RE.match(s, i):
            m = _CONT_RE.match(s, i)
            if m:
                if depth:
                    warn.append(f"{where}: continuation inside brackets")
                out.append(Element("CONT", m.group(0)))
                i = m.end()
                continue
            if c == "\n":
                warn.append(f"{where}: bare newline in text")
                out.append(Element("UNKNOWN", c))
                i += 1
                continue
        if c in " \t":
            j = i
            while j < n and s[j] in " \t":
                j += 1
            if depth:
                warn.append(f"{where}: whitespace inside brackets")
            out.append(Element("WS", s[i:j]))
            i = j
            continue
        if c == "<":
            if depth:
                warn.append(f"{where}: '<' inside brackets at offset {i}")
            if s.startswith("<!", i):
                j = s.find(">", i)
                nl = s.find("\n", i)
                if j < 0 or (0 <= nl < j):
                    warn.append(f"{where}: unclosed in-line comment at offset {i}")
                    end = nl if nl >= 0 else n
                    out.append(Element("UNKNOWN", s[i:end]))
                    i = end
                    continue
                out.append(Element("COMMENT", s[i : j + 1], s[i + 2 : j]))
                i = j + 1
                continue
            three = s[i : i + 3]
            if three in ("<->", "<~>"):
                out.append(Element("BREAK", three, three[1]))
                i += 3
                continue
            if three == "<%>":
                out.append(Element("PARA_START", three))
                i += 3
                continue
            if three == "<$>":
                out.append(Element("PARA_END", three))
                i += 3
                continue
            m = _TAG_RE.match(s, i)
            if m:
                out.append(Element("TAG", m.group(0), f"{m.group(1)}={m.group(2)}"))
                i = m.end()
                continue
            j = s.find(">", i)
            end = j + 1 if j >= 0 else n
            warn.append(f"{where}: unknown in-line construct {s[i:end]!r}")
            out.append(Element("UNKNOWN", s[i:end]))
            i = end
            continue
        if c == "@":
            m = _RARE_RE.match(s, i)
            if m:
                code = int(m.group(1))
                if not 128 <= code <= 255:
                    warn.append(f"{where}: high-ASCII code {m.group(0)} outside 128-255")
                out.append(Element("RARE", m.group(0), m.group(1)))
                i = m.end()
                continue
            warn.append(f"{where}: malformed '@' code at offset {i}")
            out.append(Element("UNKNOWN", c))
            i += 1
            continue
        if c == "?":
            if s.startswith("???", i):
                if s.startswith("????", i):
                    warn.append(f"{where}: run of 4+ '?' at offset {i}")
                out.append(Element("UNREADABLE_RUN", "???"))
                i += 3
            else:
                out.append(Element("UNREADABLE", "?"))
                i += 1
            continue
        if c == ".":
            out.append(Element("SPACE", c))
            i += 1
            continue
        if c == ",":
            out.append(Element("USPACE", c))
            i += 1
            continue
        if c == "{":
            if "}" in stop:
                warn.append(f"{where}: nested ligature")
            inner, j = _lex(s, i + 1, frozenset("}\n"), warn, where, depth + 1)
            if j < n and s[j] == "}":
                bad = [e for e in inner if e.kind not in ("GLYPH", "RARE", "UNREADABLE")]
                if bad:
                    warn.append(
                        f"{where}: ligature contains non-glyph items "
                        f"{[e.raw for e in bad]!r}"
                    )
                out.append(Element("LIGATURE", s[i : j + 1], options=(inner,)))
                i = j + 1
            else:
                warn.append(f"{where}: unclosed ligature at offset {i}")
                out.append(Element("UNKNOWN", "{"))
                i += 1
            continue
        if c == "[":
            if "]" in stop:
                warn.append(f"{where}: nested alternative reading")
            opts: list[tuple[Element, ...]] = []
            j = i + 1
            closed = False
            while True:
                inner, j = _lex(s, j, frozenset(":]\n"), warn, where, depth + 1)
                opts.append(inner)
                if j < n and s[j] == ":":
                    j += 1
                    continue
                if j < n and s[j] == "]":
                    closed = True
                break
            if closed:
                if len(opts) < 2:
                    warn.append(f"{where}: alternative reading with a single option {s[i:j+1]!r}")
                out.append(Element("ALT", s[i : j + 1], options=tuple(opts)))
                i = j + 1
            else:
                warn.append(f"{where}: unclosed alternative reading at offset {i}")
                out.append(Element("UNKNOWN", "["))
                i += 1
            continue
        if c in _SPECIAL:
            warn.append(f"{where}: stray special character {c!r} at offset {i}")
            out.append(Element("UNKNOWN", c))
            i += 1
            continue
        if ord(c) > 126 or ord(c) < 32:
            warn.append(f"{where}: non-printable/non-ASCII character {c!r} at offset {i}")
        out.append(Element("GLYPH", c))
        i += 1
    return tuple(out), i


# --------------------------------------------------------------------------------------------
# File structures
# --------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class FileHeader:
    raw: str
    magic: str          # "#=IVTFF"
    alphabet: str       # 4-char alphabet code, e.g. "Eva-", "EvaT"
    version: str        # e.g. "2.0"
    origin: str         # "M" manual, "D" database, "A" automatic
    extra: str          # anything after position 18 (e.g. " 5"); not defined by the spec


@dataclass(frozen=True)
class IvtffLocus:
    page: str                    # page name as written in the identifier ("f1r")
    number: int                  # locus number
    unit_flag: str               # locator, Table 8
    locus_type: str              # Table 9, e.g. "P0"
    transcriber: str | None      # ";X" suffix in interlinear files
    id_raw: str                  # "<f1r.1,@P0>" exactly as written
    text: str                    # text after the identifier, continuation lines joined by "\n"
    raw: str                     # the untouched source line(s), joined by "\n"
    line_no: int                 # 1-based source line of the identifier
    elements: tuple[Element, ...]
    tags: tuple[tuple[str, str], ...] = ()   # effective variables (page vars + text tags)

    @property
    def locus_id(self) -> str:
        return f"{self.page}.{self.number}"

    @property
    def kind(self) -> str:
        return locus_kind(self.locus_type)


@dataclass
class IvtffPage:
    folio: str
    variables: dict[str, str]
    header_raw: str
    line_no: int
    comments: list[tuple[int, str]] = field(default_factory=list)  # (line_no, comment line)
    loci: list[IvtffLocus] = field(default_factory=list)


@dataclass
class IvtffFile:
    path: str
    header: FileHeader
    pages: list[IvtffPage]
    comments: list[tuple[int, str]]        # comment lines before the first page header
    warnings: list[str]
    n_lines: int = 0
    blank_lines: int = 0

    @property
    def transcribers(self) -> tuple[str, ...]:
        return tuple(sorted({lc.transcriber for p in self.pages for lc in p.loci
                             if lc.transcriber is not None}))

    @property
    def is_interlinear(self) -> bool:
        return bool(self.transcribers)

    def loci(self) -> list[IvtffLocus]:
        return [lc for p in self.pages for lc in p.loci]


def serialise_locus(locus: IvtffLocus) -> str:
    """Rebuild the source line(s) of a locus from its parsed fields and elements."""
    tid = f";{locus.transcriber}" if locus.transcriber is not None else ""
    if locus.id_raw.startswith("<") and "," not in locus.id_raw:  # alternative identifier
        ident = locus.id_raw
    else:
        ident = f"<{locus.page}.{locus.number},{locus.unit_flag}{locus.locus_type}{tid}>"
    return ident + serialise_elements(locus.elements)


_HEADER_RE = re.compile(r"^#=IVTFF (.{4}) (\S+) ([MDA])(.*)$")
_PAGE_RE = re.compile(r"^<(f[0-9A-Za-z]+)>(.*)$")
_PAGE_NAME_RE = re.compile(r"^f([0-9]+)([rv])([0-9])?$|^fRos$")
_LOCUS_RE = re.compile(
    r"^<([^<>.,;\s]+)\.([0-9]+),(.)([A-Za-z][A-Za-z0-9])(?:;(.))?>"
)
_ALT_LOCUS_RE = re.compile(r"^<([A-Z]{2})([0-9]{3})(?:;(.))?>")
_VAR_RE = re.compile(r"^\$([A-Z])=(\S)$")


def _parse_page_vars(rest: str, where: str, warn: list[str]) -> dict[str, str]:
    rest_s = rest.strip()
    if not rest_s:
        return {}
    if not (rest_s.startswith("<!") and rest_s.endswith(">") and rest_s.count(">") == 1):
        warn.append(f"{where}: unexpected page header tail {rest!r}")
        return {}
    out: dict[str, str] = {}
    for item in rest_s[2:-1].split():
        m = _VAR_RE.match(item)
        if not m:
            warn.append(f"{where}: unparsed page-variable item {item!r}")
            continue
        if m.group(1) in out:
            warn.append(f"{where}: page variable ${m.group(1)} set twice")
        if m.group(1) not in PAGE_VARIABLES:
            warn.append(f"{where}: page variable ${m.group(1)} not in spec Table 6 (kept)")
        out[m.group(1)] = m.group(2)
    return out


def parse_ivtff_text(text: str, path: str = "<string>", strict: bool = False) -> IvtffFile:
    """Parse IVTFF content held in a string. See :func:`parse_ivtff`."""
    lines = text.split("\n")
    # keep "\r" handling explicit: CRLF files lose the "\r" and get one warning
    if any(ln.endswith("\r") for ln in lines):
        lines = [ln[:-1] if ln.endswith("\r") else ln for ln in lines]
        crlf = True
    else:
        crlf = False
    if lines and lines[-1] == "":
        lines = lines[:-1]
    warn: list[str] = []
    if crlf:
        warn.append(f"{path}: CRLF line endings (stripped)")
    if not lines:
        raise IvtffError(f"{path}: empty file")
    m = _HEADER_RE.match(lines[0])
    if not m:
        raise IvtffError(f"{path}: not an IVTFF file (first line {lines[0][:40]!r})")
    header = FileHeader(lines[0], "#=IVTFF", m.group(1), m.group(2), m.group(3), m.group(4))
    if len(lines[0]) < 18:
        warn.append(f"{path}:1: file header shorter than 18 characters")

    pages: list[IvtffPage] = []
    file_comments: list[tuple[int, str]] = []
    blank = 0
    cur: IvtffPage | None = None
    tags: dict[str, str] = {}
    last_num: dict[tuple[str, str | None], int] = {}
    alt_ids = False

    i = 0
    n = len(lines)
    while i + 1 < n:
        i += 1
        line = lines[i]
        ln = i + 1
        where = f"{Path(path).name}:{ln}"
        if line == "" or line.strip() == "":
            blank += 1
            continue
        c0 = line[0]
        if c0 == "#":
            (cur.comments if cur is not None else file_comments).append((ln, line))
            continue
        if c0 == "/":
            warn.append(f"{where}: continuation line without a preceding '/'-terminated line")
            continue
        if c0 != "<":
            warn.append(f"{where}: line does not start with '#', '<' or '/': {line[:40]!r}")
            continue
        # page header?
        pm = _PAGE_RE.match(line)
        if pm and not _LOCUS_RE.match(line):
            name = pm.group(1)
            if not _PAGE_NAME_RE.match(name):
                warn.append(f"{where}: page name {name!r} does not follow Section 4.2")
            variables = _parse_page_vars(pm.group(2), where, warn)
            cur = IvtffPage(name, variables, line, ln)
            pages.append(cur)
            tags = {}
            last_num = {}
            continue
        lm = _LOCUS_RE.match(line)
        am = None if lm else _ALT_LOCUS_RE.match(line)
        if not lm and not am:
            warn.append(f"{where}: unrecognised '<' line: {line[:60]!r}")
            continue
        # gather continuation lines
        raw_lines = [line]
        while raw_lines[-1].rstrip().endswith("/") and i + 1 < n and lines[i + 1].startswith("/"):
            i += 1
            raw_lines.append(lines[i])
        raw = "\n".join(raw_lines)
        if lm:
            page, num, flag, ltype, tid = lm.groups()
            id_raw = lm.group(0)
            if cur is None:
                warn.append(f"{where}: locus before any page header")
                cur = IvtffPage(page, {}, "", ln)
                pages.append(cur)
            elif page != cur.folio:
                warn.append(f"{where}: locus page {page!r} != current page {cur.folio!r}")
            if flag not in LOCATORS:
                warn.append(f"{where}: unknown locator {flag!r}")
            if ltype not in LOCUS_TYPES:
                warn.append(f"{where}: unknown locus type {ltype!r}")
        else:
            alt_ids = True
            code, num, tid = am.groups()
            id_raw = am.group(0)
            page, flag, ltype = code, "", ""
            if cur is None or cur.folio != code:
                cur = IvtffPage(code, {}, "", ln)
                pages.append(cur)
                tags = {}
                last_num = {}
        number = int(num)
        key = (page, tid)
        if key in last_num and number <= last_num[key]:
            warn.append(f"{where}: locus number {number} not increasing (previous {last_num[key]})")
        last_num[key] = number
        text = raw[len(id_raw):]
        elems = lex_text(text, warn, where)
        for e in elems:
            if e.kind == "TAG":
                k, v = e.value.split("=", 1)
                if cur.variables.get(k) != "@":
                    warn.append(f"{where}: text tag {e.raw} but page variable ${k} is not '@'")
                tags[k] = v
        eff = dict(cur.variables)
        eff.update(tags)
        cur.loci.append(IvtffLocus(
            page=page, number=number, unit_flag=flag, locus_type=ltype, transcriber=tid,
            id_raw=id_raw, text=text, raw=raw, line_no=ln, elements=elems,
            tags=tuple(sorted(eff.items())),
        ))
    if alt_ids and any(p.header_raw for p in pages):
        warn.append(f"{path}: alternative locus identifiers mixed with page headers")
    result = IvtffFile(str(path), header, pages, file_comments, warn, n_lines=n, blank_lines=blank)
    if strict and warn:
        raise IvtffError(f"{len(warn)} warning(s); first: {warn[0]}")
    return result


def parse_ivtff(path: str | Path, strict: bool = False) -> IvtffFile:
    """Parse an IVTFF 2.0 file.

    Returns an :class:`IvtffFile` with the file header, every page (folio, page variables,
    comment lines, loci) and a ``warnings`` list. Raises :class:`IvtffError` if the first line
    is not an IVTFF header (e.g. ``voyn_101.txt``), or on any warning if ``strict``.
    The file is decoded as UTF-8 (IVTFF is ASCII); undecodable bytes fall back to Latin-1
    with a warning.
    """
    p = Path(path)
    data = p.read_bytes()
    try:
        text = data.decode("utf-8")
        extra: list[str] = []
    except UnicodeDecodeError:
        text = data.decode("latin-1")
        extra = [f"{p.name}: not valid UTF-8/ASCII; decoded as Latin-1"]
    if extra and not text.startswith("#=IVTFF"):
        raise IvtffError(f"{p}: not an IVTFF file (no '#=IVTFF' header; non-ASCII content)")
    f = parse_ivtff_text(text, str(p), strict=strict)
    f.warnings[:0] = extra
    return f
