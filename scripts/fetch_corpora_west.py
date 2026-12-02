"""Fetch and normalise the western Latin-script comparison corpora (task W1-c1).

Standard library only. Re-creates, under ``data/corpora/<lang>/``:
  raw/<source_id>.<ext>   as fetched (Wikisource: JSONL of parse API responses per page)
  norm.txt                one sentence/line per line, normalised (voynich.lm.normalise)
  norm_novowel.txt        same, vowels removed
  SOURCE.json             per-source url, licence, author, title, century, genre, tokens,
                          characters, sha256 (of raw file), medical flag, pages fetched
  latin/norm_medical.txt  Latin sources flagged medical/herbal/astrological
  italian/norm_lombard.txt  Lombard sample (kept out of italian/norm.txt)

Usage:
  uv run python scripts/fetch_corpora_west.py [--lang latin italian ...] [--offline]
  --offline rebuilds norm files from raw/ without network access.
Raw files that already exist are not re-downloaded (delete them to refresh).
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
from voynich.lm.normalise import normalise_lines  # noqa: E402

CORPORA = REPO / "data" / "corpora"
UA = "corpus-fetch/0.1 (academic research; python-urllib)"
WS_LICENCE = ("Wikisource page text CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/); "
              "underlying edition public domain")
PG_LICENCE = "Public domain in the USA; Project Gutenberg License (header/footer stripped)"
DELAY = 1.0

# Title patterns of editorial (non-period) subpages to skip.
EDITORIAL = re.compile(
    r"/(Index|Indice|Illustrazioni|Appendice|Note|Nota|Notes|Introduzione|Introduction|Prefazione|Avvertenza|"
    r"Bibliografia|Additions|Taula|Noticia|Notes critiques|Index des noms propres|Glossaire|Errata)\b",
    re.I)

# Works split into hundreds of small Wikisource pages. Wikimedia throttled this client
# (HTTP 429, Retry-After 35-55 s) during W1-c1, so these are fetched only with --all.
OPTIONAL = {"la_legenda_aurea", "la_gesta_romanorum", "la_petrarca_familiares", "it_tesoro_latini",
            "it_sacchetti_trecentonovelle", "it_decameron", "ca_muntaner", "ca_tirant"}
# Second W1-c1 decision: every remaining Latin/Italian/Catalan Wikisource source is optional too
# (throttling stalled the fetch); the default run uses GitHub (Perseus, UD) and the Gutenberg mirror.
OPTIONAL_WS_LANGS = {"latin", "italian", "catalan"}

ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV",
         "XV", "XVI", "XVII", "XVIII", "XIX", "XX", "XXI", "XXII", "XXIII", "XXIV", "XXV", "XXVI",
         "XXVII", "XXVIII", "XXIX", "XXX", "XXXI", "XXXII"]

# ---------------------------------------------------------------- source specs
# kind: ws_tree (all subpages "<prefix>/..." or the page itself), ws_pages (explicit titles),
#       conllu (UD files), gutenberg (plain text).
SOURCES: list[dict] = [
    # ---------------- Latin: medical / herbal / astrological subset
    dict(id="la_pliny_nh_12_32", lang="latin", kind="perseus", medical=True,
         files=["phi0978/phi001/phi0978.phi001.perseus-lat2.xml"], books={str(n) for n in range(12, 33)},
         author="Plinius Maior", title="Naturalis Historia, libri XII-XXXII (botany, medicinal plants, materia medica)",
         century="1st (copied and used throughout the middle ages)", genre="natural history / materia medica"),
    dict(id="la_celsus_de_medicina", lang="latin", kind="perseus", medical=True,
         files=[f"phi0836/phi002/phi0836.phi002.perseus-lat{v}.xml" for v in (4, 5, 6)], books=None,
         author="A. Cornelius Celsus", title="De medicina (Perseus; books deduplicated across the 3 files)",
         century="1st (rediscovered 15th)", genre="medicine"),
    dict(id="la_macer_floridus", lang="latin", kind="ws_tree", wiki="la", medical=True,
         prefix="De viribus herbarum", author="Odo Magdunensis (Macer Floridus)", title="De viribus herbarum",
         century="11th", genre="herbal (verse)"),
    dict(id="la_isidore_etym_med", lang="latin", kind="ws_pages", wiki="la", medical=True,
         pages=["Etymologiarum libri XX/Liber IV", "Etymologiarum libri XX/Liber XVII"],
         author="Isidorus Hispalensis", title="Etymologiae IV (De medicina) and XVII (De rebus rusticis: plants)",
         century="7th (medieval school text)", genre="encyclopedia: medicine, plants"),
    # ---------------- Latin: general prose of the period
    dict(id="la_isidore_etym_rest", lang="latin", kind="ws_pages", wiki="la", medical=False,
         pages=[f"Etymologiarum libri XX/Liber {r}" for r in ROMAN[:20] if r not in ("IV", "XVII")],
         author="Isidorus Hispalensis", title="Etymologiae (other books)", century="7th (medieval school text)",
         genre="encyclopedia"),
    dict(id="la_albertus_de_animalibus", lang="latin", kind="ws_tree", wiki="la", medical=False,
         prefix="De animalibus", author="Albertus Magnus", title="De animalibus", century="13th",
         genre="natural philosophy"),
    dict(id="la_legenda_aurea", lang="latin", kind="ws_tree", wiki="la", medical=False,
         prefix="Legenda aurea", author="Iacobus de Voragine", title="Legenda aurea", century="13th",
         genre="hagiography"),
    dict(id="la_gesta_romanorum", lang="latin", kind="ws_tree", wiki="la", medical=False,
         prefix="Gesta Romanorum (Oesterley)", author="anonymous", title="Gesta Romanorum (ed. Oesterley)",
         century="14th", genre="exempla"),
    dict(id="la_petrarca_familiares", lang="latin", kind="ws_tree", wiki="la", medical=False,
         prefix="Epistole familiares", author="Francesco Petrarca", title="Epistolae familiares",
         century="14th", genre="letters"),
    dict(id="la_boccaccio_genealogiae", lang="latin", kind="ws_tree", wiki="la", medical=False,
         prefix="De genealogiis deorum gentilium", author="Giovanni Boccaccio",
         title="De genealogiis deorum gentilium", century="14th", genre="mythography"),
    dict(id="la_boccaccio_casibus", lang="latin", kind="ws_tree", wiki="la", medical=False,
         prefix="De casibus virorum illustrium", author="Giovanni Boccaccio",
         title="De casibus virorum illustrium", century="14th", genre="moral history"),
    dict(id="la_boccaccio_mulieribus", lang="latin", kind="ws_tree", wiki="la", medical=False,
         prefix="De mulieribus claris", author="Giovanni Boccaccio", title="De mulieribus claris",
         century="14th", genre="biography"),
    dict(id="la_boccaccio_epistolae", lang="latin", kind="ws_tree", wiki="la", medical=False,
         prefix="Epistolae (Boccacius)", author="Giovanni Boccaccio", title="Epistolae", century="14th",
         genre="letters"),
    dict(id="la_ud_ittb", lang="latin", kind="conllu", medical=False,
         repo="UD_Latin-ITTB", files=["la_ittb-ud-train.conllu", "la_ittb-ud-dev.conllu", "la_ittb-ud-test.conllu"],
         author="Thomas de Aquino", title="UD Latin-ITTB (Summa contra gentiles, Scriptum super Sententiis)",
         century="13th", genre="scholastic theology"),
    dict(id="la_ud_udante", lang="latin", kind="conllu", medical=False,
         repo="UD_Latin-UDante",
         files=["la_udante-ud-train.conllu", "la_udante-ud-dev.conllu", "la_udante-ud-test.conllu"],
         author="Dante Alighieri", title="UD Latin-UDante (Latin works)", century="14th",
         genre="letters, treatises"),
    # ---------------- Italian (Tuscan unless flagged)
    *[dict(id=f"it_mvillani_cronica_v{i + 1}", lang="italian", kind="gutenberg", medical=False, ebook=69898 + i,
           start_at=r"(?m)^(LIBRO|CAPITOLO) [A-Z]+", cut_at=r"(?m)^\s*\[?Nota del [Tt]rascrittore",
           drop_regex=r"(?m)^\s*(LIBRO|CAPITOLO) [A-Z ]+\.?\s*$",
           author="Matteo Villani", title=f"Cronica di Matteo Villani, vol. {i + 1}", century="14th",
           genre="chronicle") for i in range(5)],
    dict(id="it_tesoro_latini", lang="italian", kind="ws_tree", wiki="it", medical=False,
         prefix="Il Tesoro (Latini)", author="Brunetto Latini, volg. Bono Giamboni",
         title="Il Tesoro (volgarizzamento)", century="13th", genre="encyclopedia (natural philosophy, astronomy, ethics)"),
    dict(id="it_ricette_cucina", lang="italian", kind="ws_tree", wiki="it", medical=False,
         prefix="LVII Ricette d'un libro di cucina", author="anonymous", title="LVII ricette d'un libro di cucina",
         century="14th", genre="recipes (culinary)"),
    dict(id="it_decameron", lang="italian", kind="ws_tree", wiki="it", medical=False, prefix="Decameron",
         author="Giovanni Boccaccio", title="Decameron", century="14th", genre="novelle"),
    dict(id="it_villani_nuova_cronica", lang="italian", kind="ws_tree", wiki="it", medical=False,
         prefix="Nuova Cronica", author="Giovanni Villani", title="Nuova Cronica", century="14th",
         genre="chronicle"),
    dict(id="it_sacchetti_trecentonovelle", lang="italian", kind="ws_tree", wiki="it", medical=False,
         prefix="Il Trecentonovelle", author="Franco Sacchetti", title="Il Trecentonovelle", century="14th",
         genre="novelle"),
    dict(id="it_lombard_bonvesin", lang="italian", kind="ws_pages", wiki="it", medical=False, dialect="lombard",
         tree=True,
         pages=["Libro delle Tre Scritture", "De quinquaginta curialitatibus ad mensam", "Vita Beati Alexii",
                "De agricola desperato", "De quindecim miraculis que debent apparere ante diem judicii"],
         author="Bonvesin de la Riva", title="Vernacular poems (Old Milanese)", century="13th",
         genre="didactic verse"),
    # ---------------- Occitan
    dict(id="oc_chanson_croisade", lang="occitan", kind="ws_tree", wiki="fr", medical=False,
         prefix="La Chanson de la croisade contre les albigeois/Chanson",
         drop_regex=r"(?m)^\s*(chanson|de la croisade|contre les albigeois)\.?\s*$",
         author="Guilhem de Tudela and anonymous continuator",
         title="La Chanson de la croisade albigeoise (ed. P. Meyer 1875)", century="13th", genre="verse chronicle"),
    # ---------------- Catalan
    dict(id="ca_desclot", lang="catalan", kind="ws_tree", wiki="ca", medical=False,
         prefix="Crònica de Bernat Desclot", author="Bernat Desclot", title="Crònica", century="13th",
         genre="chronicle"),
    dict(id="ca_muntaner", lang="catalan", kind="ws_tree", wiki="ca", medical=False,
         prefix="Chronik des edlen en Ramon Muntaner", author="Ramon Muntaner", title="Crònica (ed. Lanz 1844)",
         century="14th", genre="chronicle"),
    dict(id="ca_llull_amic", lang="catalan", kind="ws_tree", wiki="ca", medical=False,
         prefix="Llibre d'Amic e Amat", author="Ramon Llull", title="Llibre d'Amic e Amat", century="13th",
         genre="mystical prose"),
    dict(id="ca_llull_besties", lang="catalan", kind="ws_tree", wiki="ca", medical=False,
         prefix="Llibre de les besties (1905)", author="Ramon Llull", title="Llibre de les bèsties",
         century="13th", genre="fable"),
    dict(id="ca_llull_alquimia", lang="catalan", kind="ws_tree", wiki="ca", medical=False,
         prefix="L'Art de la Alquimia", author="attrib. Ramon Llull", title="L'Art de la Alquimia",
         century="14th-15th (pseudo-Llull)", genre="alchemy"),
    dict(id="ca_metge_griselda", lang="catalan", kind="ws_tree", wiki="ca", medical=False,
         prefix="Historia de Valter e de la pacient Griselda", author="Bernat Metge",
         title="Història de Valter e de la pacient Griselda", century="14th", genre="novella"),
    dict(id="ca_tirant", lang="catalan", kind="ws_tree", wiki="ca", medical=False,
         prefix="Tirant lo Blanch (1905)", author="Joanot Martorell, Martí Joan de Galba",
         title="Tirant lo Blanch (ed. 1905)", century="15th", genre="romance"),
    # ---------------- Old French
    dict(id="fro_ud_profiterole", lang="old_french", kind="conllu", medical=False,
         repo="UD_Old_French-PROFITEROLE",
         files=["fro_profiterole-ud-train.conllu", "fro_profiterole-ud-dev.conllu",
                "fro_profiterole-ud-test.conllu"],
         author="various", title="UD Old_French-PROFITEROLE (from SRCMF / BFM texts)",
         century="9th-13th (mostly 12th-13th)", genre="mixed: epic, romance, hagiography, chronicle"),
    dict(id="fro_aucassin", lang="old_french", kind="ws_pages", wiki="fr", medical=False,
         pages=["Aucassin et Nicolette (Mario Roques)/Aucassin et Nicolette"], author="anonymous",
         title="Aucassin et Nicolette (ed. M. Roques)", century="13th", genre="chantefable"),
    # ---------------- English control
    dict(id="en_culpeper", lang="english", kind="gutenberg", medical=True, ebook=49513,
         cut_at=r"\n\s*Transcriber.s Notes:\s*\n",
         author="Nicholas Culpeper", title="Culpeper's Complete Herbal", century="17th (control only)",
         genre="herbal"),
]


# ---------------------------------------------------------------- HTTP
def http_get(url: str, *, tries: int = 6) -> bytes:
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    data = gzip.decompress(data)
                return data
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise
            wait = int(e.headers.get("Retry-After", "0") or 0) or 5 * 2 ** attempt
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            wait = 5 * 2 ** attempt
        print(f"  retry {attempt + 1} in {wait}s: {url[:120]}", flush=True)
        time.sleep(wait)
    raise RuntimeError(f"failed: {url}")


def ws_api(wiki: str, **params) -> dict:
    params = {"format": "json", "formatversion": "2", **params}
    url = f"https://{wiki}.wikisource.org/w/api.php?" + urllib.parse.urlencode(params)
    for attempt in range(4):
        d = json.loads(http_get(url).decode("utf-8"))
        if "error" in d and d["error"].get("code") in ("ratelimited", "maxlag"):
            time.sleep(10 * (attempt + 1))
            continue
        time.sleep(DELAY)
        return d
    return d


def ws_subpages(wiki: str, prefix: str) -> list[str]:
    titles, cont = [], {}
    while True:
        d = ws_api(wiki, action="query", list="allpages", apprefix=prefix + "/", aplimit="500",
                   apfilterredir="nonredirects", **cont)
        titles += [p["title"] for p in d["query"]["allpages"]]
        if "continue" not in d:
            break
        cont = {"apcontinue": d["continue"]["apcontinue"]}
    return titles


# ---------------------------------------------------------------- HTML -> text
SKIP_TAGS = {"table", "sup", "style", "script", "h1", "h2", "h3", "h4", "h5", "h6", "math", "figure",
             "figcaption", "noscript"}
SKIP_CLASSES = {"reference", "references", "reflist", "mw-references-wrap", "noprint", "ws-noexport",
                "toc", "navbox", "mw-editsection", "pagenum", "ws-pagenum", "mw-heading", "titulus",
                "header", "ws-header", "headertemplate", "licenseContainer", "mw-cite-backlink", "thumb",
                "mw-empty-elt", "error", "sisitem", "Versus", "versus", "numero", "linenum", "noexport",
                "mw-kartographer-maplink", "interProject", "hiddenStructure"}
SKIP_IDS = {"toc", "headertemplate", "headerContainer", "navigazione", "nav", "footertemplate"}
VOID = {"br", "img", "hr", "wbr", "meta", "link", "input", "col", "area", "base", "source"}
BLOCK = {"p", "div", "br", "li", "tr", "dd", "dt", "blockquote", "pre", "ul", "ol", "dl", "center", "poem"}


class TextExtractor(HTMLParser):
    """Collects body text; drops headings, notes, tables, navigation and link-only list items."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.stack: list[tuple[str, bool]] = []  # (tag, skipping)
        self.li_buf: list[list[str]] | None = None
        self.li_link = 0
        self.in_a = 0

    def _skipping(self) -> bool:
        return bool(self.stack) and self.stack[-1][1]

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in VOID:
            if tag == "br" and not self._skipping():
                self._emit("\n")
            return
        cls = set((a.get("class") or "").split())
        skip = self._skipping() or tag in SKIP_TAGS or bool(cls & SKIP_CLASSES) or a.get("id") in SKIP_IDS \
            or "display:none" in (a.get("style") or "").replace(" ", "")
        self.stack.append((tag, skip))
        if skip:
            return
        if tag in BLOCK:
            self._emit("\n")
        if tag == "li":
            self.li_buf, self.li_link = [], 0
        if tag == "a":
            self.in_a += 1

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        # pop to the matching tag (tolerate sloppy HTML)
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                was_skip = self.stack[i][1]
                parent_skip = self.stack[i - 1][1] if i > 0 else False
                del self.stack[i:]
                if was_skip and not parent_skip:
                    return
                if was_skip:
                    return
                break
        else:
            return
        if tag == "a" and self.in_a:
            self.in_a -= 1
        if tag == "li" and self.li_buf is not None:
            text = "".join(self.li_buf)
            if not text.strip() or self.li_link < 0.8 * len(text.strip()):
                self.out.append(text)
            self.li_buf = None
        if tag in BLOCK:
            self._emit("\n")

    def _emit(self, s: str) -> None:
        if self.li_buf is not None:
            self.li_buf.append(s)
        else:
            self.out.append(s)

    def handle_data(self, data):
        if self._skipping():
            return
        if self.li_buf is not None and self.in_a:
            self.li_link += len(data.strip())
        self._emit(data)

    def text(self) -> str:
        return "".join(self.out)


ROMAN_LINE = re.compile(r"(?m)^[ \t]*(?:[IVXLCDM]+|[ivxlcdm]+\.)[ \t]*\.?[ \t]*$")
DEHYPHEN = re.compile(r"(\w)[-­][ \t]*\d*[ \t]*\n[ \t]*\d*[ \t]*(\w)")


def html_to_text(src: str) -> str:
    p = TextExtractor()
    p.feed(src)
    p.close()
    t = p.text().replace("­", "")
    t = DEHYPHEN.sub(r"\1\2", t)
    t = re.sub(r"[ \t]+", " ", t)
    return re.sub(r"\n\s*\n+", "\n", t)


# ---------------------------------------------------------------- fetchers (write raw/)
def fetch_ws(spec: dict, raw: Path) -> dict:
    wiki = spec["wiki"]
    if spec["kind"] == "ws_tree":
        titles = ws_subpages(wiki, spec["prefix"]) or [spec["prefix"]]
    else:
        titles = []
        for t in spec["pages"]:
            subs = ws_subpages(wiki, t) if spec.get("tree") else []
            titles += [t] + subs
    titles = [t for t in titles if not EDITORIAL.search(t)]
    n_ok, missing = 0, []
    with gzip.open(raw, "wt", encoding="utf-8", newline="") as fh:
        for t in titles:
            d = ws_api(wiki, action="parse", page=t, prop="text|revid", redirects="1",
                       disableeditsection="1", disablelimitreport="1")
            if "error" in d:
                missing.append(t)
                print(f"  missing: {t} ({d['error'].get('code')})", flush=True)
                continue
            p = d["parse"]
            fh.write(json.dumps({"title": p["title"], "revid": p.get("revid"), "html": p["text"]},
                                ensure_ascii=False) + "\n")
            n_ok += 1
    base = f"https://{wiki}.wikisource.org/wiki/"
    return {"url": base + urllib.parse.quote((spec.get("prefix") or spec["pages"][0]).replace(" ", "_")),
            "pages_fetched": n_ok, "pages_missing": missing}


def fetch_conllu(spec: dict, raw: Path) -> dict:
    base = f"https://raw.githubusercontent.com/UniversalDependencies/{spec['repo']}/master/"
    with gzip.open(raw, "wb") as fh:
        for f in spec["files"]:
            fh.write(http_get(base + f))
    lic = http_get(base + "LICENSE.txt").decode("utf-8", "replace").strip().splitlines()
    readme = http_get(base + "README.md").decode("utf-8", "replace")
    m = re.search(r"^License:\s*(.+)$", readme, re.M)
    return {"url": f"https://github.com/UniversalDependencies/{spec['repo']}",
            "files": [base + f for f in spec["files"]],
            "licence_detail": (m.group(1).strip() if m else "") or (lic[0] if lic else "")}


PERSEUS = "https://raw.githubusercontent.com/PerseusDL/canonical-latinLit/master/data/"
PERSEUS_LICENCE = "CC BY-SA 4.0 (PerseusDL canonical-latinLit README)"


def fetch_perseus(spec: dict, raw: Path) -> dict:
    with gzip.open(raw, "wt", encoding="utf-8", newline="") as fh:
        for f in spec["files"]:
            fh.write(json.dumps({"file": f, "xml": http_get(PERSEUS + f).decode("utf-8")}, ensure_ascii=False) + "\n")
    return {"url": PERSEUS + spec["files"][0], "files": [PERSEUS + f for f in spec["files"]]}


TEI_SKIP = {"note", "head", "bibl", "ref", "gap", "del", "sic", "orig", "app", "rdg"}


def _tei_text(el, out: list[str]) -> None:
    tag = el.tag.rsplit("}", 1)[-1]
    if tag not in TEI_SKIP:
        if el.text:
            out.append(el.text)
        for ch in el:
            _tei_text(ch, out)
            if ch.tail:
                out.append(ch.tail)
        if tag in ("p", "l", "div", "lb"):
            out.append("\n")


def perseus_text(spec: dict, raw: Path) -> str:
    import xml.etree.ElementTree as ET
    seen, parts = set(), []
    with gzip.open(raw, "rt", encoding="utf-8") as fh:
        for line in fh:
            root = ET.fromstring(json.loads(line)["xml"].encode("utf-8"))
            for div in root.iter():
                if div.tag.endswith("div") and div.get("subtype") == "book":
                    n = div.get("n")
                    if n in seen or (spec["books"] is not None and n not in spec["books"]):
                        continue
                    seen.add(n)
                    out: list[str] = []
                    _tei_text(div, out)
                    parts.append("".join(out))
    spec["_books_found"] = sorted(seen, key=lambda x: (len(x), x))
    return "\n".join(parts)


def fetch_gutenberg(spec: dict, raw: Path) -> dict:
    n = str(spec["ebook"])
    path = "/".join(n[:-1]) + f"/{n}/{n}-0.txt"
    url = f"https://gutenberg.pglaf.org/{path}"
    raw.write_bytes(http_get(url))
    return {"url": url, "landing": f"https://www.gutenberg.org/ebooks/{n}"}


# ---------------------------------------------------------------- raw -> text
def text_from_raw(spec: dict, raw: Path) -> str:
    if spec["kind"] == "perseus":
        return perseus_text(spec, raw)
    if spec["kind"] in ("ws_tree", "ws_pages"):
        parts = []
        with gzip.open(raw, "rt", encoding="utf-8") as fh:
            for line in fh:
                rec = json.loads(line)
                if EDITORIAL.search(rec["title"]):
                    continue
                parts.append(html_to_text(rec["html"]))
        t = "\n".join(parts)
        t = re.sub(r"[(\[]\s*(?:p|pag|fol|f|c)\.\s*\d+[rv]?\s*[)\]]", " ", t)  # editorial page refs "(p. 1)"
        t = ROMAN_LINE.sub("", t)  # chapter/laisse numbers printed alone on a line
        if spec.get("drop_regex"):
            t = re.sub(spec["drop_regex"], "", t, flags=re.I)
        return t
    if spec["kind"] == "conllu":
        sents, forms = [], []
        with gzip.open(raw, "rt", encoding="utf-8") as fh:
            for line in fh:
                line = line.rstrip("\n")
                if line.startswith("# text ="):
                    sents.append(line[len("# text ="):].strip())
                    forms = None
                elif not line:
                    if forms:
                        sents.append(" ".join(forms))
                    forms = []
                elif not line.startswith("#") and forms is not None:
                    cols = line.split("\t")
                    if len(cols) > 1 and cols[0].isdigit():
                        forms.append(cols[1])
        return "\n".join(sents)
    if spec["kind"] == "gutenberg":
        t = raw.read_bytes().decode("utf-8", "replace").replace("\r\n", "\n")
        s = re.search(r"\*\*\* ?START OF (THE|THIS) PROJECT GUTENBERG.*?\*\*\*", t)
        e = re.search(r"\*\*\* ?END OF (THE|THIS) PROJECT GUTENBERG", t)
        t = t[s.end() if s else 0: e.start() if e else len(t)]
        if spec.get("start_at"):
            m = re.search(spec["start_at"], t)
            if m:
                t = t[m.start():]
        if spec.get("cut_at"):
            m = re.search(spec["cut_at"], t)
            if m:
                t = t[:m.start()]
        if spec.get("drop_regex"):
            t = re.sub(spec["drop_regex"], "", t)
        t = re.sub(r"\[(Illustration|Footnote|Transcriber)[^\]]*\]", " ", t, flags=re.S)
        # Gutenberg wraps prose at ~70 columns: join wrapped lines inside paragraphs.
        t = DEHYPHEN.sub(r"\1\2", t)
        return "\n".join(p.replace("\n", " ") for p in re.split(r"\n\s*\n", t))
    raise ValueError(spec["kind"])


# ---------------------------------------------------------------- main
def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def licence_for(spec: dict, meta: dict) -> str:
    if spec["kind"].startswith("ws_"):
        return WS_LICENCE
    if spec["kind"] == "gutenberg":
        return PG_LICENCE
    if spec["kind"] == "perseus":
        return PERSEUS_LICENCE
    return meta.get("licence_detail") or "see repository LICENSE.txt"


def build_lang(lang: str, offline: bool, fetch_all: bool = False) -> None:
    d = CORPORA / lang
    (d / "raw").mkdir(parents=True, exist_ok=True)
    old = {}
    if (d / "SOURCE.json").exists():
        old = {s["id"]: s for s in json.loads((d / "SOURCE.json").read_text(encoding="utf-8"))["sources"]}
    entries, outs = [], {}
    for spec in [s for s in SOURCES if s["lang"] == lang]:
        ext = {"gutenberg": "txt"}.get(spec["kind"], "jsonl.gz" if spec["kind"].startswith("ws") else "conllu.gz")
        raw = d / "raw" / f"{spec['id']}.{ext}"
        meta = {k: v for k, v in old.get(spec["id"], {}).items()
                if k in ("url", "files", "landing", "pages_fetched", "pages_missing", "licence_detail", "fetched")}
        if not raw.exists():
            optional = spec["id"] in OPTIONAL or (spec["kind"].startswith("ws") and lang in OPTIONAL_WS_LANGS)
            if offline or (optional and not fetch_all):
                why = "offline" if offline else "optional; use --all"
                print(f"[{lang}] {spec['id']}: no raw file, skipped ({why})")
                entries.append({"id": spec["id"], "status": "not_fetched", "reason": why,
                                "author": spec["author"], "title": spec["title"], "century": spec["century"]})
                continue
            print(f"[{lang}] fetching {spec['id']} ...", flush=True)
            part = raw.with_name(raw.name + ".part")  # renamed only when complete
            try:
                fetcher = {"conllu": fetch_conllu, "gutenberg": fetch_gutenberg, "perseus": fetch_perseus}.get(spec["kind"], fetch_ws)
                meta = fetcher(spec, part)
                meta["fetched"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                part.replace(raw)
            except Exception as e:  # record and move on
                print(f"[{lang}] FAILED {spec['id']}: {e!r}", flush=True)
                part.unlink(missing_ok=True)
                entries.append({"id": spec["id"], "status": "failed", "error": repr(e)})
                continue
        text = text_from_raw(spec, raw)
        lines = normalise_lines(text, lang)
        nov = normalise_lines(text, lang, vowels=False)
        tokens = sum(len(l.split()) for l in lines)
        chars = sum(len(l.replace(" ", "")) for l in lines)
        bucket = spec.get("dialect", "main")
        outs.setdefault(bucket, ([], []))
        outs[bucket][0].extend(lines)
        outs[bucket][1].extend(nov)
        if spec.get("medical"):
            outs.setdefault("medical", ([], []))
            outs["medical"][0].extend(lines)
            outs["medical"][1].extend(nov)
        e = {"id": spec["id"], "status": "ok", "file": f"raw/{raw.name}",
             "licence": licence_for(spec, meta), "author": spec["author"], "title": spec["title"],
             "century": spec["century"], "genre": spec["genre"], "medical": bool(spec.get("medical")),
             "dialect": spec.get("dialect"), "in_norm_txt": bucket == "main",
             "tokens": tokens, "characters": chars, "lines": len(lines), "sha256": sha256(raw),
             "raw_bytes": raw.stat().st_size, **meta}
        if "_books_found" in spec:
            e["books_found"] = spec["_books_found"]
        entries.append(e)
        print(f"[{lang}] {spec['id']}: {tokens:,} tokens, {chars:,} chars", flush=True)

    def write(name: str, lines: list[str]) -> None:
        (d / name).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    names = {"main": ("norm.txt", "norm_novowel.txt"), "medical": ("norm_medical.txt", "norm_medical_novowel.txt"),
             "lombard": ("norm_lombard.txt", "norm_lombard_novowel.txt")}
    files = {}
    for bucket, (lines, nov) in outs.items():
        a, b = names[bucket]
        write(a, lines)
        write(b, nov)
        files[a] = {"sha256": sha256(d / a), "tokens": sum(len(l.split()) for l in lines),
                    "characters": sum(len(l.replace(" ", "")) for l in lines), "lines": len(lines)}
        files[b] = {"sha256": sha256(d / b)}
    inv = {}
    for l in outs.get("main", ([], []))[0]:
        for c in l.replace(" ", ""):
            inv[c] = inv.get(c, 0) + 1
    doc = {"language": lang, "task": "W1-c1", "script": "scripts/fetch_corpora_west.py",
           "normaliser": "src/voynich/lm/normalise.py (normalise_lines)",
           "notes": "tokens = whitespace tokens in norm output; characters = letters excluding spaces/newlines; "
                    "sha256 of raw file as stored (Wikisource raw = gzipped JSONL of parse API responses).",
           "outputs": files, "char_inventory_norm_txt": dict(sorted(inv.items())), "sources": entries}
    (d / "SOURCE.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> None:
    global DELAY
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--lang", nargs="*", default=sorted({s["lang"] for s in SOURCES}))
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--delay", type=float, default=DELAY)
    ap.add_argument("--all", action="store_true", help="also fetch the OPTIONAL many-page Wikisource works")
    a = ap.parse_args(argv)
    DELAY = a.delay
    for lang in a.lang:
        build_lang(lang, a.offline, a.all)


if __name__ == "__main__":
    main()
