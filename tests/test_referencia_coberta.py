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


def test_artigo_inexistente_na_norma_citada_se_abstem(corpus):
    for q in ("O que diz o art. 999 do CDC?", "art. 999 da Lei 8.078/1990"):
        r = _responder(corpus, q)
        assert r["abstem"] and "art. 999" in r["motivo_abstencao"] and not r["citacoes"], r["motivo_abstencao"]


def test_um_dos_artigos_citados_existe_nao_se_abstem_por_isso(corpus):
    motivo = Gate(corpus, APELIDOS).check("arts. 6º e 999 do CDC")["motivo"]
    assert motivo is None
    assert Gate(corpus, APELIDOS).check("arts. 6º e 999 do CDC")["avisos"] == ["O art. 999 de CDC não foi encontrado no acervo."]
    assert Gate(corpus, APELIDOS).check("art. 6º do CDC")["avisos"] == []
