import pytest

from justino.advanced import Directed, Lexicon
from justino.retrieval import Lexical


@pytest.fixture(scope="module")
def d(corpus):
    return Directed(Lexical(corpus), corpus, aliases=[])


def test_artigo_da_lei_vai_primeiro(d):
    hits = d.search("o que diz o art. 6º da Lei 8.078?")
    assert hits[0].unit_id == "FED-LEI-8078:art.6"
    assert d.last.diretos == ["FED-LEI-8078:art.6"]


def test_sumula_por_numero_vai_primeiro(d):
    assert d.search("Súmula 1")[0].unit_id == "STJ-SUM:1"
    assert d.search("Súmula Vinculante 1")[0].unit_id == "STF-SV:1"


def test_artigo_solto_nao_escolhe_norma(d):
    d.search("o que diz o art. 5º?")
    assert d.last.diretos == []          # sem norma na pergunta: ambíguo, a busca direta não chuta


def test_norma_so_mencionada_nao_gera_unidade_direta(d):
    d.search("art. 1º da Lei 14.133")
    assert d.last.diretos == [] and d.last.normas_alvo == []


def test_filtro_de_esfera(d):
    hits = d.search("conselho contribuição iluminação prescrição", k=10, esferas=["federal"])
    assert hits and all(d.meta(h.unit_id)[1] == "federal" for h in hits)
    with pytest.raises(ValueError):
        d.search("x", esferas=["marciana"])


def test_filtro_temporal_exclui_normas_posteriores(d):
    ate = d.search("conselho municipal de transporte", promulgada_ate="2025-12-31")
    assert "CAS-LC-139:art.1" not in [h.unit_id for h in ate]
    todas = d.search("conselho municipal de transporte")
    assert "CAS-LC-139:art.1" in [h.unit_id for h in todas]


def test_filtro_sem_revogados(d):
    hits = d.search("Súmula 2 enunciado antigo cancelado", sem_revogados=True)
    assert "STJ-SUM:2" not in [h.unit_id for h in hits]
    assert d.last.removidos_por_filtro >= 1


def test_norma_principal_antes_de_mera_mencao(corpus):
    # CAS-LEI-1:art.2 apenas CITA a Lei Complementar 139; o conteúdo dela está em CAS-LC-139:art.1
    d = Directed(Lexical(corpus), corpus, aliases=[], boost=None)
    hits = d.search("Lei Complementar Municipal 139 contratações conselho")
    ids = [h.unit_id for h in hits]
    assert ids.index("CAS-LC-139:art.1") < ids.index("CAS-LEI-1:art.2")


def test_lexico_expande_linguagem_leiga():
    lx = Lexicon.load()
    assert "dispensa" in lx.expand("meu patrão quer me mandar embora").split()
    assert lx.expand("pergunta sem termo conhecido xyz") == "pergunta sem termo conhecido xyz"
