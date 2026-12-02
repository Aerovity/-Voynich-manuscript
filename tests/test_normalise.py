import pytest

from voynich.lm import normalise as N


def test_merge_tables():
    assert N.U_V_MERGE == {"v": "u"}
    assert N.I_J_MERGE == {"j": "i"}


def test_latin_uv_ij_merge():
    assert N.normalise("Vivus iuvenis Jovis", "latin") == "uiuus iuuenis iouis"


def test_lowercase_punct_digits_removed():
    assert N.normalise("Herbarum quasdam, [12] dicturus; (vires)!", "latin") == "herbarum quasdam dicturus uires"


def test_diacritics_and_ligatures_folded():
    assert N.normalise("città perché Cæsar œuvre ſanctus", "italian") == "citta perche caesar oeuure sanctus"
    assert N.normalise("Çò és ñ", "catalan") == "co es n"


def test_apostrophe_joins_clitics():
    assert N.normalise("l'amore dell’anima", "italian") == "lamore dellanima"


def test_abbreviation_not_expanded():
    assert N.normalise("dñs", "latin") == "dns"


def test_no_vowels():
    assert N.normalise("Iuvenis est in aqua", "latin", vowels=False) == "ns st n q"
    assert N.normalise("a e i", "latin", vowels=False) == ""


def test_only_letters_survive():
    out = N.normalise("Ave & vale — «Maria» 1492 † ¶", "latin")
    assert out == "aue uale maria"
    assert set(out) <= set("abcdefghiklmnopqrstuwxyz ")
    assert "j" not in out and "v" not in out


def test_unknown_language():
    with pytest.raises(ValueError):
        N.normalise("x", "klingon")


def test_split_and_lines():
    assert N.split_sentences("Primo. Secundo; tertio\nquarto") == ["Primo", "Secundo", "tertio", "quarto"]
    assert N.normalise_lines("Vae! 12.\nJam.", "latin") == ["uae", "iam"]
    assert N.normalise_lines("Vae! Jam.", "latin", vowels=False) == ["m"]


def test_pure_and_idempotent():
    s = "Rosa rubicunda, ja vista."
    once = N.normalise(s, "occitan")
    assert N.normalise(once, "occitan") == once
