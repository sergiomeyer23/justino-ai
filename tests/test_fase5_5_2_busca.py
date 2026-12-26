"""Fase 5.2: pesos por campo, consulta tratada, sinônimos e roteamento.

Tudo atrás de flag; o padrão continua sendo a baseline lexical.
"""
import json
from pathlib import Path

import pytest

from justino import segment as seg
from justino.advanced import Directed, Lexicon
from justino.answer import Gate, answer
from justino.consulta import radical, tratado
from justino.ingest import write_db
from justino.retrieval import Corpus, Lexical

RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def acervo(tmp_path_factory):
    normas = [
        seg.Norm("BR-DL-2848", "Código Penal (Decreto-Lei 2.848/1940)", "Decreto-Lei",
                 "federal", 4, "t.md", numero="2848", data="1940-12-07"),
        seg.Norm("BR-LEI-5172", "Código Tributário Nacional (Lei 5.172/1966)", "Lei Ordinária",
                 "federal", 4, "t.md", numero="5172", data="1966-10-25"),
        seg.Norm("BR-LEI-8078", "Código de Defesa do Consumidor (Lei 8.078/1990)", "Lei Ordinária",
                 "federal", 4, "t.md", numero="8078", data="1990-09-11",
                 ementa="Dispõe sobre a proteção do consumidor."),
    ]
    unidades = [
        seg.Unit("BR-DL-2848:art.121", "BR-DL-2848", "artigo", "Art. 121", "TÍTULO I",
                 "Art. 121. Matar alguém: Pena - reclusão, de seis a vinte anos."),
        seg.Unit("BR-LEI-5172:art.121", "BR-LEI-5172", "artigo", "Art. 121", "",
                 "Art. 121. O sujeito passivo da obrigação principal é a pessoa obrigada ao pagamento."),
        seg.Unit("BR-LEI-8078:art.49", "BR-LEI-8078", "artigo", "Art. 49", "",
                 "Art. 49. O consumidor pode desistir do contrato, no prazo de 7 dias a contar de "
                 "sua assinatura, sempre que a contratação ocorrer fora do estabelecimento comercial."),
    ]
    db = str(tmp_path_factory.mktemp("f52") / "t.db")
    write_db(normas, unidades, db).close()
    return Corpus(db), unidades


def test_texto_oficial_byte_a_byte(acervo):
    corpus, unidades = acervo
    for u in unidades:
        gravada = corpus.unit(u.unit_id)
        assert gravada["text"].encode("utf8") == u.text.encode("utf8")
    # tratamento só na cópia indexável
    tratado_db = corpus.con.execute(
        "SELECT corpo_tratado FROM chunks WHERE unit_id='BR-LEI-8078:art.49'").fetchone()[0]
    assert tratado_db == tratado("Art. 49 " + unidades[2].text)


def test_acentos_nao_mudam_ranking(acervo):
    corpus, _ = acervo
    lex = Lexical(corpus)
    com = [h.unit_id for h in lex.search("proteção do consumidor desistir", k=3)]
    sem = [h.unit_id for h in lex.search("protecao do consumidor desistir", k=3)]
    assert com == sem and com[0] == "BR-LEI-8078:art.49"


def test_pesos_por_campo(acervo):
    corpus, _ = acervo
    hits = Lexical(corpus, pesos=(3, 3, 2, 2, 1)).search("Código Penal artigo 121", k=3)
    assert hits[0].unit_id == "BR-DL-2848:art.121"
    with pytest.raises(ValueError):
        Lexical(corpus, pesos=(1, 1))


def test_radical_flag(acervo):
    corpus, _ = acervo
    assert radical("contratações") == "contrat"
    hits = Lexical(corpus, radical=True).search("desistindo do contrato", k=3)
    assert hits and hits[0].unit_id == "BR-LEI-8078:art.49"


def test_roteamento_referencia_exata_art121(acervo):
    corpus, _ = acervo
    for q in ("O que diz o artigo 121 do Código Penal?", "art. 121 do CP"):
        hits = Directed(Lexical(corpus), corpus).search(q, k=3)
        assert hits[0].unit_id == "BR-DL-2848:art.121", q


def test_sinonimos_expandem_e_gate_cobre(acervo):
    corpus, _ = acervo
    lexicon = Lexicon.load()
    assert "desistir do contrato" in lexicon.terms("comprei pela internet e me arrependi")
    hits = Lexical(corpus, lexicon=lexicon).search(
        "comprei pela internet e me arrependi, posso devolver o produto?", k=3)
    assert hits[0].unit_id == "BR-LEI-8078:art.49"
    gate = Gate(corpus, lexicon=lexicon)
    r = answer(corpus, "comprei pela internet e me arrependi, posso devolver o produto?",
               hits, gate=gate, min_cov=0.35)
    assert not r["abstem"]


def test_pares_proibidos_e_justificativa():
    d = json.loads((RAIZ / "config" / "sinonimos.json").read_text(encoding="utf8"))
    assert all(e.get("justificativa") for e in d["entradas"])
    pares = {(p["a"], p["b"]) for p in d["pares_proibidos"]}
    assert ("prescrição", "decadência") in pares and ("furto", "roubo") in pares
    lx = Lexicon.load()  # arquivo atual passa na validação
    assert "decadência" not in lx.terms("prescrição da dívida")
    with pytest.raises(ValueError):
        Lexicon([{"leigo": ["prescrição"], "termos": ["decadência"], "justificativa": "x"}],
                d["pares_proibidos"])
    with pytest.raises(ValueError):
        Lexicon([{"leigo": ["x"], "termos": ["y"]}])  # sem justificativa
