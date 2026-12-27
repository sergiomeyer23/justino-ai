"""Fase 5.3: RRF com pesos, reranqueador atrás de flag e caminho de volta."""
import pytest

from justino import segment as seg
from justino.ingest import write_db
from justino.retrieval import Corpus, Hit, Lexical, RERANK_MODELS, Reranked, rrf


@pytest.fixture(scope="module")
def corpus(tmp_path_factory):
    normas = [seg.Norm("BR-LEI-8078", "Código de Defesa do Consumidor (Lei 8.078/1990)",
                       "Lei Ordinária", "federal", 4, "t.md", numero="8078", data="1990-09-11")]
    unidades = [
        seg.Unit("BR-LEI-8078:art.18", "BR-LEI-8078", "artigo", "Art. 18", "",
                 "Art. 18. Os fornecedores respondem pelos vícios de qualidade do produto."),
        seg.Unit("BR-LEI-8078:art.49", "BR-LEI-8078", "artigo", "Art. 49", "",
                 "Art. 49. O consumidor pode desistir do contrato no prazo de 7 dias."),
    ]
    db = str(tmp_path_factory.mktemp("f53") / "t.db")
    write_db(normas, unidades, db).close()
    return Corpus(db)


def test_rrf_pesos_mudam_ordem():
    a = [Hit("x", 1), Hit("y", 0.5)]
    b = [Hit("y", 1), Hit("x", 0.5)]
    assert rrf([a, b], weights=[3, 1])[0].unit_id == "x"
    assert rrf([a, b], weights=[1, 3])[0].unit_id == "y"
    assert rrf([a, b])[0].unit_id in ("x", "y")  # empate: ordem estável


def test_reranqueador_reordena_com_scorer_injetado(corpus):
    base = Lexical(corpus)
    # scorer que prefere o documento com "desistir" (art. 49)
    r = Reranked(base, corpus, depth=10,
                 scorer=lambda q, docs: [10.0 if "desistir" in d else 0.0 for d in docs])
    hits = r.search("consumidor produto contrato", k=2)
    assert hits[0].unit_id == "BR-LEI-8078:art.49"
    assert not r.falhou


def test_reranqueador_que_falha_devolve_ordem_da_base(corpus):
    base = Lexical(corpus)
    esperado = [h.unit_id for h in base.search("consumidor produto contrato", k=2)]

    def quebra(q, docs):
        raise RuntimeError("modelo indisponível")

    r = Reranked(base, corpus, scorer=quebra)
    assert [h.unit_id for h in r.search("consumidor produto contrato", k=2)] == esperado
    assert r.falhou


def test_reranqueador_sem_licenca_comercial_e_recusado(corpus):
    with pytest.raises(ValueError):
        Reranked(Lexical(corpus), corpus, model="jinaai/jina-reranker-v2-base-multilingual")
    # só licenças compatíveis com uso comercial do dono no registro
    assert {lic for _, lic in RERANK_MODELS.values()} <= {"apache-2.0", "mit"}


def test_api_c52_sem_matriz_cai_para_so_palavras(corpus, monkeypatch):
    from justino.api import Backend

    monkeypatch.setenv("JUSTINO_RETRIEVAL", "C52_minilm")
    monkeypatch.setenv("JUSTINO_INDEX", "/nao-existe")
    base = Backend().base_retriever(corpus)
    assert isinstance(base, Lexical) and base.pesos == (3, 3, 2, 2, 1)
    monkeypatch.setenv("JUSTINO_RETRIEVAL", "A52")
    assert isinstance(Backend().base_retriever(corpus), Lexical)
