from justino import segment as seg


def test_art_regex_no_false_suffix():
    m = seg.ART_RE.match("Art. 1º A República Federativa")
    assert m and m.group(1) == "1" and m.group(2) is None


def test_art_regex_suffix_letter():
    m = seg.ART_RE.match("Art. 67-A O servidor")
    assert m and m.group(1) == "67" and m.group(2) == "A"


def test_art_regex_thousands():
    assert seg.ART_RE.match("Art. 1.045. Texto").group(1) == "1.045"


def test_clean_ligatures_and_nbsp():
    assert seg.clean("ﬁscalização\u00a0da ﬂora") == "fiscalização da flora"


def test_parse_stj_official_status():
    txt = "● SÚMULA 10 VEJA MAIS\nTexto dez.\n\f● SÚMULA 11 (SÚMULA CANCELADA) VEJA MAIS\nTexto onze.\n"
    out = seg.parse_stj_official(txt)
    assert set(out) == {10, 11}
    assert out[11]["cancelada"] is True and out[10]["cancelada"] is False
