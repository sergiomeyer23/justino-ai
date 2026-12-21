from justino.retrieval import Hit, Lexical, query_tokens, rrf, structured_refs


def test_query_tokens_drop_stopwords_keep_numbers():
    t = query_tokens("Qual é a súmula 650 do STJ?")
    assert "650" in t and "qual" not in t


def test_lexical_finds_unit_without_accents(corpus):
    hits = Lexical(corpus).search("contribuicao iluminacao publica", k=3)
    assert hits[0].unit_id == "CAS-LEI-1:art.1"


def test_lexical_empty_query(corpus):
    assert Lexical(corpus).search("de a o", k=3) == []


def test_rrf_prefers_agreement():
    a = [Hit("x", 1), Hit("y", 1), Hit("z", 1)]
    b = [Hit("y", 1), Hit("x", 1), Hit("w", 1)]
    out = rrf([a, b], k=3)
    assert {out[0].unit_id, out[1].unit_id} == {"x", "y"}


def test_rrf_formula():
    out = rrf([[Hit("x", 0)]], k=1, c=60)
    assert abs(out[0].score - 1 / 61) < 1e-12


def test_structured_refs():
    r = structured_refs("Súmula vinculante 11 e art. 1.045 do CPC")
    assert r["sumulas"] == [11] and r["vinculante"] and r["artigos"] == ["1045"]
