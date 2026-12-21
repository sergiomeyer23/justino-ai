"""Sigla e "art. N" da própria referência contam como cobertos; o limiar não muda (erro da 0.5.0)."""
from justino.advanced import Directed
from justino.answer import Gate, answer
from justino.refs import Alias
from justino.retrieval import Hit, Lexical

APELIDOS = [Alias("FED-LEI-8078", "CDC", "sigla", "teste", "lei")]


def _responder(corpus, q, hits=None):
    hits = hits or Directed(Lexical(corpus), corpus, aliases=APELIDOS).search(q, k=10)
    return answer(corpus, q, hits, gate=Gate(corpus, APELIDOS), min_cov=0.35)


def test_sigla_e_artigo_da_norma_citada_contam_como_cobertos(corpus):
    for q in ("art. 6º do CDC", "O que diz o art. 6º do CDC?"):
        r = _responder(corpus, q)
        assert not r["abstem"], r["motivo_abstencao"]
        assert r["citacoes"][0]["unit_id"] == "FED-LEI-8078:art.6"


def test_trecho_de_outra_norma_nao_ganha_cobertura(corpus):
    r = _responder(corpus, "O que diz o art. 6º do CDC?", [Hit("FED-CF-1988:art.6", 1.0)])
    assert r["abstem"] and "cobrem pouco" in r["motivo_abstencao"]


def test_sem_norma_citada_nada_muda(corpus):
    r = _responder(corpus, "O que diz o art. 6º?", [Hit("FED-LEI-8078:art.6", 1.0)])
    assert r["abstem"] and "cobrem pouco" in r["motivo_abstencao"]
