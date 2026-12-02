"""Fetch and normalise the W1-c2 comparison corpora (German, Hebrew, Arabic, Greek).

Standard library only (plus voynich.lm.normalise_nonlatin, itself pure stdlib).
Usage:  uv run python scripts/fetch_corpora_other.py [de he ar grc]

For each language writes data/corpora/<lang>/raw/ (files as fetched),
norm.txt, norm_novowel.txt (German and Greek only: Hebrew/Arabic are consonantal
scripts) and SOURCE.json. Re-running re-uses raw files already on disk if present.
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import html
import io
import json
import re
import sys
import tarfile
import time
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
from voynich.lm.normalise_nonlatin import alphabet, normalise  # noqa: E402

CORPORA = REPO / "data" / "corpora"
UA = {"User-Agent": "voynich-lab-corpus-fetch/0.1 (research; stdlib urllib)"}
FOLDER = {"de": "german", "he": "hebrew", "ar": "arabic", "grc": "greek"}
SENT_MAX = 60  # long runs without sentence punctuation are cut into lines of <= 60 words


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def fetch(url: str, dest: Path) -> bytes:
    if dest.is_file() and dest.stat().st_size > 0:
        return dest.read_bytes()
    dest.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
                data = r.read()
            dest.write_bytes(data)
            time.sleep(0.5)
            return data
        except Exception as e:  # noqa: BLE001
            if attempt == 3:
                raise
            print(f"retry {url}: {e}", file=sys.stderr)
            time.sleep(5 * (attempt + 1))
    raise RuntimeError("unreachable")


def chunk_lines(segments: list[str], lang: str) -> list[str]:
    """Normalise segments and cut each into <= SENT_MAX-word lines."""
    out = []
    for seg in segments:
        norm = normalise(seg, lang)
        for line in norm.split("\n"):
            w = line.split()
            for i in range(0, len(w), SENT_MAX):
                if w[i:i + SENT_MAX]:
                    out.append(" ".join(w[i:i + SENT_MAX]))
    return out


def split_sentences(text: str, marks: str) -> list[str]:
    return [s for s in re.split("[" + re.escape(marks) + "]", text) if s.strip()]


def finish(lang: str, items: list[dict], note: dict) -> None:
    folder = CORPORA / FOLDER[lang]
    all_lines: list[str] = []
    for it in items:
        lines = it.pop("_lines")
        it["tokens"] = sum(len(l.split()) for l in lines)
        it["characters"] = sum(len(l) for l in lines)  # letters + inner spaces, no newlines
        all_lines.extend(lines)
    has_vowels = lang in ("de", "grc")
    (folder / "norm.txt").write_text("\n".join(all_lines) + "\n", encoding="utf-8", newline="\n")
    nv_lines = []
    if has_vowels:
        nv = normalise("\n".join(all_lines), lang, vowels=False)
        nv_lines = nv.split("\n")
        (folder / "norm_novowel.txt").write_text(nv + "\n", encoding="utf-8", newline="\n")
    tok = sum(it["tokens"] for it in items)
    med = sum(it["tokens"] for it in items if it["medical"])
    used = sorted(set("".join(all_lines)) - {" "})
    meta = {
        "language": lang, "folder": FOLDER[lang],
        "generated": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        "script": "scripts/fetch_corpora_other.py",
        "normaliser": "voynich.lm.normalise_nonlatin.normalise(text, lang)",
        "alphabet": alphabet(lang), "alphabet_size": len(alphabet(lang)),
        "alphabet_observed": "".join(used),
        "alphabet_novowel": alphabet(lang, vowels=False) if has_vowels else None,
        "total_tokens": tok, "total_characters": sum(it["characters"] for it in items),
        "lines": len(all_lines), "medical_tokens": med,
        "medical_share": round(med / tok, 4) if tok else 0.0,
        "norm_sha256": sha256((folder / "norm.txt").read_bytes()),
        "norm_novowel_sha256": sha256((folder / "norm_novowel.txt").read_bytes()) if has_vowels else None,
        "norm_novowel_tokens": sum(len(l.split()) for l in nv_lines) if has_vowels else None,
        **note, "files": items,
    }
    (folder / "SOURCE.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{lang}: {tok} tokens, {meta['total_characters']} chars, medical {meta['medical_share']}, "
          f"alphabet {len(used)} observed")


# ---------------------------------------------------------------- German ----
REF_URL = "https://zenodo.org/api/records/5793616/files/ReF-v1.0.2.tar.gz/content"
REM_URL = "https://zenodo.org/api/records/13982324/files/ReM-v2.1_tei.zip/content"
REF_MEDICAL = {"F116", "F205", "F073", "F120"}   # Iatromath. Hausbuch, Hortus sanitatis, Cirurgia, Ulmer Wundarznei
REF_ASTRO = {"F116", "F219", "F029"}             # Iatromath. Hausbuch, Mondbuch, Practica
REF_EXTRA = {"F219"}                              # verse but astrological: include
REM_SEL = {  # ReM medical/natural-science texts; century from ReM ANNIS group (corpus/details.html)
    "M015": ("12th c. (2nd half)", True, False), "M016": ("12th c. (2nd half)", True, False),
    "M017": ("12th c. (2nd half)", True, False), "M072": ("12th c. (2nd half)", True, False),
    "M125": ("12th c. (2nd half)", True, False), "M220M": ("11th-12th c.", True, False),
    "M220P": ("11th-12th c.", True, False), "M302": ("13th c. (2nd half)", True, False),
    "M225": ("12th c. (2nd half)", False, True),
}
_TOK_RE = re.compile(r'<tok_anno\b([^>]*?)(?:/>|>(.*?)</tok_anno>)', re.S)


def _ref_text(xml: str) -> list[str]:
    toks = []
    for attrs, inner in _TOK_RE.findall(xml):
        m = re.search(r'\butf="([^"]*)"', attrs)
        if not m:
            continue
        pos = re.search(r'<pos tag="([^"]*)"', inner or "")
        if pos and pos.group(1).startswith("FM"):
            continue  # foreign (mostly Latin) material
        toks.append(html.unescape(m.group(1)))
    return split_sentences(" ".join(toks), ".!?:;/")


def do_german() -> None:
    raw = CORPORA / "german" / "raw"
    ref_b = fetch(REF_URL, raw / "ReF-v1.0.2.tar.gz")
    rem_b = fetch(REM_URL, raw / "ReM-v2.1_tei.zip")
    items = []
    with tarfile.open(fileobj=io.BytesIO(ref_b), mode="r:gz") as tf:
        members = {}
        for mem in tf:  # stream in archive order (random access into .gz is quadratic)
            if mem.isfile() and mem.name.endswith(".xml"):
                members[mem.name] = tf.extractfile(mem).read()
        for name in sorted(members):
            mem = tarfile.TarInfo(name)
            b = members[name]
            s = b.decode("utf-8")
            h = re.search(r"<header>(.*?)</header>", s, re.S)
            h = html.unescape(h.group(1)) if h else ""

            def g(k: str) -> str:
                m = re.search(r"^\s*" + k + r":\s*(.*)$", h, re.M)
                return m.group(1).strip() if m else ""
            sig = Path(mem.name).stem
            t, genre = g("time"), g("genre")
            if not (t.startswith("14") or t.startswith("15")):
                continue
            if genre != "P" and sig not in REF_EXTRA:
                continue
            items.append({
                "id": f"ReF/{sig}", "url": REF_URL, "archive_member": mem.name,
                "licence": "CC BY-SA 4.0 (ReF LICENSE file; Zenodo record lists CC BY 4.0)",
                "author": g("text-author") or "-", "title": g("text"), "date": g("date"),
                "century": f"{t[:2]}th c." + {"1": " (1st half)", "2": " (2nd half)"}.get(t[3:4], ""),
                "genre": f"{genre}; {g('text-type')}", "medical": sig in REF_MEDICAL,
                "astrological": sig in REF_ASTRO, "sha256": sha256(b),
                "_lines": chunk_lines(_ref_text(s), "de"),
            })
    with zipfile.ZipFile(io.BytesIO(rem_b)) as zf:
        for name in sorted(zf.namelist()):
            sig = Path(name).stem
            if sig not in REM_SEL:
                continue
            b = zf.read(name)
            s = b.decode("utf-8")
            title = html.unescape(re.search(r"<title>(.*?)</title>", s).group(1))
            body = s[s.find("<body"):]
            words = []
            for tag, norm in re.findall(r'<(w|pc)\b[^>]*?\bnorm="([^"]*)"', body):
                words.append("." if tag == "pc" else html.unescape(norm))
            cent, med, astro = REM_SEL[sig]
            items.append({
                "id": f"ReM/{sig}", "url": REM_URL, "archive_member": name,
                "licence": "CC BY-SA 4.0", "author": "-", "title": title, "date": "-",
                "century": cent, "genre": "Wissen(-schaft): medical/natural lore (ReM)",
                "medical": med, "astrological": astro, "sha256": sha256(b),
                "_lines": chunk_lines(split_sentences(" ".join(words), ".!?:;/"), "de"),
            })
    finish("de", items, {
        "sources": ["Referenzkorpus Fruehneuhochdeutsch (ReF) v1.0.2, Zenodo 10.5281/zenodo.5793616",
                    "Referenzkorpus Mittelhochdeutsch (ReM) v2.1 TEI, Zenodo 10.5281/zenodo.13982324"],
        "selection": "ReF: all prose (genre P) texts dated 14th-15th c. plus F219 (verse Mondbuch); "
                     "tokens from tok_anno/@utf, FM* (foreign-material) tokens dropped. "
                     "ReM: medical/lunar texts only, tokens from w/@norm.",
    })


# ---------------------------------------------------------------- Hebrew ----
SEF = "https://storage.googleapis.com/sefaria-export/json/"
HE_SEL = [  # (path under json/, century, genre, medical, astrological)
    ("Halakhah/Mishneh Torah/Sefer Madda/Mishneh Torah, Human Dispositions/Hebrew/Wikisource Mishneh Torah.json",
     "12th c.", "law/ethics; ch. 4 regimen of health", True, False),
    ("Halakhah/Mishneh Torah/Sefer Zemanim/Mishneh Torah, Sanctification of the New Month/Hebrew/Wikisource Mishneh Torah.json",
     "12th c.", "law; calendrical astronomy", False, True),
    ("Jewish Thought/Rishonim/Guide for the Perplexed/Hebrew/Moreh Nevuchim, translated by Ibn Tibon.json",
     "12th c. (Hebrew tr. 1204)", "philosophy (incl. physics, cosmology)", False, False),
    ("Jewish Thought/Rishonim/Duties of the Heart/Duties of the Heart/Hebrew/Chovat Halevavot, Warsaw 1875.json",
     "11th c. (Hebrew tr. 1161)", "ethics/philosophy", False, False),
    ("Jewish Thought/Rishonim/Sefer HaIkkarim/Hebrew/Sefer Ha-'ikkarim.json",
     "15th c.", "philosophy", False, False),
    ("Musar/Rishonim/Orchot Tzadikim/Hebrew/Torat Emet 357.json", "15th c.", "ethics", False, False),
    ("Jewish Thought/Rishonim/The Wars of the Lord/Hebrew/Milhamot Hashem, Leipzig, 1866.json",
     "14th c.", "philosophy (incl. astronomy/astrology)", False, True),
]


def _flatten(x) -> list[str]:
    if isinstance(x, str):
        return [x]
    if isinstance(x, list):
        return [s for y in x for s in _flatten(y)]
    if isinstance(x, dict):
        return [s for y in x.values() for s in _flatten(y)]
    return []


def _strip_markup(s: str) -> str:
    s = re.sub(r"<(small|sup|i class=\"footnote\")[^>]*>.*?</\1?[a-z]*>", " ", s, flags=re.S)
    s = re.sub(r"<i class=\"footnote\">.*?</i>", " ", s, flags=re.S)
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"\([^()]{0,80}\)|\[[^\[\]]{0,80}\]", " ", s)  # citations / editorial insertions
    return html.unescape(s)


def do_hebrew() -> None:
    raw = CORPORA / "hebrew" / "raw"
    items = []
    for path, cent, genre, med, astro in HE_SEL:
        url = SEF + urllib.parse.quote(path)
        b = fetch(url, raw / path.replace("/", "__"))
        d = json.loads(b.decode("utf-8"))
        segs = []
        for seg in _flatten(d.get("text", [])):
            segs.extend(split_sentences(_strip_markup(seg), ".:?!"))
        items.append({
            "id": f"Sefaria/{d.get('title')}/{d.get('versionTitle')}", "url": url,
            "licence": d.get("license", "unknown"), "version_source": d.get("versionSource"),
            "author": {"Mishneh": "Maimonides", "Guide": "Maimonides (tr. Samuel ibn Tibbon)",
                       "Duties": "Bahya ibn Paquda (tr. Judah ibn Tibbon)", "Sefer": "Joseph Albo",
                       "Orchot": "anonymous", "The Wars": "Gersonides"}.get(
                next((k for k in ("Mishneh", "Guide", "Duties", "Sefer", "Orchot", "The Wars")
                      if d.get("title", "").startswith(k)), ""), "-"),
            "title": d.get("title"), "date": "-", "century": cent, "genre": genre,
            "medical": med, "astrological": astro, "sha256": sha256(b),
            "_lines": chunk_lines(segs, "he"),
        })
    finish("he", items, {
        "sources": ["Sefaria-Export public GCS bucket (index: github.com/Sefaria/Sefaria-Export books.json)"],
        "selection": "Medieval Hebrew prose, specific (unpointed where available) versions; HTML, "
                     "<small>/<sup>/footnotes and short parenthesised/bracketed citations removed; "
                     "niqqud stripped by the normaliser. No norm_novowel.txt: consonantal script.",
    })


# ---------------------------------------------------------------- Arabic ----
OITI = "https://raw.githubusercontent.com/OpenITI/0450AH/master/data/0428IbnSina/0428IbnSina.QanunFiTibb/"
AR_FILE = "0428IbnSina.QanunFiTibb.Shamela0010706-ara1.completed"


def _openiti_paragraphs(s: str) -> list[str]:
    if "#META#Header#End#" in s:
        s = s.split("#META#Header#End#", 1)[1]
    paras: list[str] = []
    for line in s.splitlines():
        line = re.sub(r"PageV\d+P\d+|ms\d+", " ", line)
        if line.startswith("~~"):
            if paras:
                paras[-1] += " " + line[2:]
            continue
        if line.startswith("#"):
            paras.append(re.sub(r"^#+\s*\|*\s*", "", line))
    return paras


def do_arabic() -> None:
    raw = CORPORA / "arabic" / "raw"
    b = fetch(OITI + AR_FILE, raw / AR_FILE)
    yb = fetch(OITI + AR_FILE.replace(".completed", ".yml"), raw / AR_FILE.replace(".completed", ".yml"))
    segs = []
    for p in _openiti_paragraphs(b.decode("utf-8")):
        segs.extend(split_sentences(p, ".:؟!۔"))
    items = [{
        "id": "OpenITI/0428IbnSina.QanunFiTibb.Shamela0010706-ara1", "url": OITI + AR_FILE,
        "metadata_url": OITI + AR_FILE.replace(".completed", ".yml"), "metadata_sha256": sha256(yb),
        "licence": "OpenITI: no LICENSE in the GitHub repo; OpenITI corpus releases are distributed "
                   "for research under CC BY-NC-SA 4.0 (not re-verified in this task); source edition "
                   "digitised by al-Maktaba al-Shamela",
        "author": "Ibn Sina (Avicenna), d. 428 AH / 1037 CE", "title": "al-Qanun fi al-tibb",
        "date": "c. 1025 CE", "century": "11th c.", "genre": "medicine (incl. materia medica, book II)",
        "medical": True, "astrological": False, "sha256": sha256(b),
        "_lines": chunk_lines(segs, "ar"),
    }]
    finish("ar", items, {
        "sources": ["OpenITI 0450AH repository on GitHub"],
        "selection": "Whole Qanun (OpenITI 'completed' cleaned version); mARkdown header, page and "
                     "milestone tags removed; '~~' continuation lines joined. No norm_novowel.txt: "
                     "consonantal script (harakat stripped).",
    })


# ----------------------------------------------------------------- Greek ----
F1K = "https://raw.githubusercontent.com/OpenGreekAndLatin/First1KGreek/master/data/"
GRC_SEL = [  # (path, author, title, century)
    ("tlg0656/tlg001/tlg0656.tlg001.1st1K-grc1.xml", "Dioscorides Pedanius", "De materia medica", "1st c. CE"),
    ("tlg0656/tlg002/tlg0656.tlg002.1st1K-grc1.xml", "Dioscorides Pedanius (attrib.)",
     "Euporista vel De simplicibus medicinis", "1st c. CE"),
    ("tlg0057/tlg077/tlg0057.tlg077.1st1K-grc1.xml", "Galen",
     "De compositione medicamentorum per genera", "2nd c. CE"),
    ("tlg0057/tlg076/tlg0057.tlg076.1st1K-grc1.xml", "Galen",
     "De compositione medicamentorum secundum locos", "2nd c. CE"),
]


def _tei_body_text(s: str) -> list[str]:
    body = s[s.find("<body"):]
    body = re.sub(r"<(note|bibl|del|ref|head|label|sic|orig|rdg)\b[^>]*>.*?</\1>", " ", body, flags=re.S)
    body = re.sub(r"\s+", " ", body)  # source-file newlines are formatting, not text
    body = re.sub(r"-\s*<lb\b[^>]*/>\s*", "", body)  # hyphenated line breaks
    body = re.sub(r"<(lb|pb|milestone|cb)\b[^>]*/>", " ", body)
    body = re.sub(r"</(p|div|l|ab)>", "\n", body)
    body = html.unescape(re.sub(r"<[^>]+>", " ", body))
    out = []
    for para in body.split("\n"):
        out.extend(split_sentences(para, ".;··;"))
    return out


def do_greek() -> None:
    raw = CORPORA / "greek" / "raw"
    items = []
    for path, author, title, cent in GRC_SEL:
        b = fetch(F1K + path, raw / Path(path).name)
        s = b.decode("utf-8")
        lic = re.search(r"<licence[^>]*>(.*?)</licence>", s, re.S)
        ed = re.search(r"<editor>(.*?)</editor>", s, re.S)
        items.append({
            "id": f"First1KGreek/{Path(path).stem}", "url": F1K + path,
            "licence": re.sub(r"\s+", " ", lic.group(1)).strip() if lic else "CC BY-SA 4.0",
            "author": author, "title": title, "edition": ed.group(1).strip() if ed else "-",
            "date": "-", "century": cent, "genre": "medicine / pharmacology",
            "medical": True, "astrological": False, "sha256": sha256(b),
            "_lines": chunk_lines(_tei_body_text(s), "grc"),
        })
    finish("grc", items, {
        "sources": ["OpenGreekAndLatin First1KGreek (GitHub), CC BY-SA 4.0"],
        "selection": "Ancient Greek medical/pharmacological prose (no openly licensed Byzantine medical "
                     "text found in First1KGreek within the time budget); TEI notes/heads/apparatus removed.",
    })


DISPATCH = {"de": do_german, "he": do_hebrew, "ar": do_arabic, "grc": do_greek}

if __name__ == "__main__":
    for lang in (sys.argv[1:] or list(DISPATCH)):
        DISPATCH[lang]()
