from justino.answer import Gate, answer, coverage
from justino.retrieval import Hit, Lexical


def test_flags_cancelada_and_revogado(corpus):
    assert corpus.unit("STJ-SUM:2")["situacao"] == "cancelada"
    assert corpus.unit("FED-LEI-2:art.2")["situacao"] == "revogado_marcado"
    assert "dispositivo_alterado" in corpus.unit("FED-LEI-2:art.1")["flags"]


def test_norma_revogada_flag(corpus):
    assert "norma_revogada_na_fonte" in corpus.unit("FED-LEI-2:art.1")["flags"]


def test_vinculante_vs_comum(corpus):
    assert "sumula_vinculante" in corpus.unit("STF-SV:1")["flags"]
    assert "sumula_comum_persuasiva" in corpus.unit("STJ-SUM:1")["flags"]


def test_municipal_vigencia_nao_verificada(corpus):
    assert "vigencia_nao_verificada" in corpus.unit("CAS-LEI-1:art.1")["flags"]


def test_gate_nonexistent_sumula(corpus):
    assert Gate(corpus).reason("O que diz a súmula 999 do STJ?", []) is not None
    assert Gate(corpus).reason("O que diz a súmula 1 do STJ?", [Hit("STJ-SUM:1", 1)]) is None


def test_gate_unknown_law_number(corpus):
    assert Gate(corpus).reason("O que diz a Lei 7.777/2023?", [Hit("CAS-LEI-1:art.1", 1)]) is not None


def test_answer_cites_and_warns(corpus):
    hits = Lexical(corpus).search("sumula cancelada enunciado antigo", k=3)
    a = answer(corpus, "enunciado antigo cancelado", hits, Gate(corpus))
    assert not a["abstem"] and a["citacoes"][0]["avisos"]
    assert "não é parecer" in a["aviso"]


def test_answer_abstains_on_low_coverage(corpus):
    hits = Lexical(corpus).search("saúde alimentação", k=3)
    a = answer(corpus, "regras de licenciamento ambiental para mineradoras no Paraná", hits, Gate(corpus), min_cov=0.5)
    assert a["abstem"] and a["citacoes"] == []


def test_coverage_range():
    assert coverage("iluminação pública", "contribuição de iluminação pública") == 1.0
    assert coverage("foguete lunar", "iluminação pública") == 0.0


def test_stj_alterada_flag():
    from justino import segment as seg
    from justino.legal import annotate_unit
    n = seg.Norm("STJ-SUM", "t", "sumula", "tribunal", 9, "x")
    u = seg.Unit("STJ-SUM:9", "STJ-SUM", "sumula", "Súmula 9", "", "x", meta={"status_oficial": "ALTERADA", "cancelada": False})
    sit, flags = annotate_unit(n, u)
    assert "alterada_no_stj" in flags and sit == "vigente_sem_marca"


def test_marcas_de_revogado_e_de_consolidacao_viram_aviso():
    from justino.answer import unit_warnings

    u = {"situacao": "", "flags": '["trecho_revogado_ou_vetado", "consolidacao_possivelmente_desatualizada"]'}
    avisos = unit_warnings(u, None)
    assert any("revogado ou vetado" in a for a in avisos)
    assert any("Consolidação possivelmente desatualizada" in a for a in avisos)
    # com as emendas já listadas pela norma, não repete o aviso genérico
    st = {"classe": "alterada", "marcadores": {"emendas_nao_consolidadas": "faltam a ELO 9"}}
    avisos = unit_warnings(u, st)
    assert any("faltam a ELO 9" in a for a in avisos) and not any("Consolidação possivelmente" in a for a in avisos)
