"""Regressão do portão de abstenção e da presença de normas (Fase 3).

Os dois casos que falharam na Fase 2:
  - norma só MENCIONADA em outro documento (Lei 14.133 no acervo real);
  - "Lei Municipal de Cascavel 7.919", que o regex antigo não reconhecia.
Aqui usam-se números sintéticos para não depender do acervo real.
"""
import pytest

from justino import refs as R
from justino.answer import Gate, answer
from justino.presence import NormResolver, sumula_presence
from justino.retrieval import Hit


@pytest.fixture(scope="module")
def gate(corpus):
    return Gate(corpus)


def pres(gate, q):
    return [(r["referencia"], r["presenca"]) for r in gate.check(q)["referencias"]]


def test_mencionada_nao_e_presente(gate):
    # Lei 14.133 só aparece citada dentro de outra lei: não há o texto dela
    r = gate.check("O que diz a Lei 14.133/2021 sobre dispensa de licitação?")["referencias"][0]
    assert r["presenca"] == "apenas_mencionada" and r["n_mencoes"] >= 1
    assert gate.reason("O que diz a Lei 14.133/2021?") is not None


def test_mencionada_lei_complementar_com_numero_curto_no_formato_do_texto(gate):
    # LC 139 existe como norma (integral); precisa ser reconhecida mesmo citada por "lei complementar 139"
    assert pres(gate, "o que fala a lei complementar 139?")[0][1] == "integral"


def test_municipal_com_nome_do_municipio_e_reconhecida(gate):
    # formato que o regex da Fase 2 não lia
    refs = R.parse_normas("Lei Municipal de Cascavel 7.001 institui o quê?")
    assert refs and refs[0].numero == "7001" and refs[0].esfera == "municipal" and refs[0].municipio == "Cascavel"
    # norma existente, mas só com a ementa -> parcial (não abstém, mas avisa)
    assert pres(gate, "Lei Municipal de Cascavel 7.001")[0][1] == "parcial"


def test_municipal_ausente_abstem_com_motivo_explicito(gate):
    ref = gate.check("Lei Municipal de Cascavel 7.919 institui o quê?")
    assert ref["referencias"][0]["presenca"] == "ausente"
    assert "não consta do acervo" in ref["motivo"]
    a = answer(gate.c, "Lei Municipal de Cascavel 7.919 institui o quê?", [Hit("CAS-LEI-1:art.1", 1)], gate)
    assert a["abstem"] and a["citacoes"] == []


def test_norma_integral_nao_abstem(gate):
    assert gate.reason("O que diz a Lei 8.078?", [Hit("FED-LEI-8078:art.6", 1)]) is None
    assert pres(gate, "art. 6 da Lei 8.078/1990")[0][1] == "integral"


def test_esfera_distingue_numeros_iguais(gate):
    # Lei federal 8.078 existe; "Lei Municipal 8.078" não
    assert pres(gate, "Lei Municipal 8.078")[0][1] != "integral"


def test_apelido_resolve_para_norma_oficial_e_ausente_se_nao_estiver_no_acervo(gate):
    # no acervo sintético não há a Lei Maria da Penha: o apelido resolve, mas a norma está ausente
    r = gate.check("Maria da Penha vale para irmão?")["referencias"]
    assert r and r[0]["presenca"] == "ausente"


def test_sumula_cancelada_e_marcada(corpus):
    s = sumula_presence(corpus.con, R.parse("súmula 2 do STJ").sumulas[0])
    assert s.presenca == "integral"


def test_sumula_inexistente_e_do_stf_comum(corpus):
    assert sumula_presence(corpus.con, R.parse("súmula 999 do STJ").sumulas[0]).presenca == "ausente"
    assert sumula_presence(corpus.con, R.parse("súmula 279 do STF").sumulas[0]).presenca == "ausente"
    assert sumula_presence(corpus.con, R.parse("súmula vinculante 1").sumulas[0]).presenca == "integral"
    assert sumula_presence(corpus.con, R.parse("súmula 1 do TST").sumulas[0]).presenca == "ausente"


def test_resposta_traz_status_das_referencias(gate):
    a = answer(gate.c, "O que diz a Lei 8.078?", [Hit("FED-LEI-8078:art.6", 1)], gate)
    assert a["status_referencias"] and a["status_referencias"][0]["presenca"] == "integral"
