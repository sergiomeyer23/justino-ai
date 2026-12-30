"""Integração com o banco real (gitignored). Ignorado se o banco não existir; não usa texto do acervo no repositório."""
import os

import pytest

from justino.answer import Gate
from justino.retrieval import Corpus

DB = os.environ.get("JUSTINO_DB", "data/justino.db")
pytestmark = pytest.mark.skipif(not os.path.exists(DB), reason="banco local ausente")


@pytest.fixture(scope="module")
def gate():
    return Gate(Corpus(DB))


def pres(gate, q):
    return [(r["presenca"], tuple(r["norm_ids"])) for r in gate.check(q)["referencias"]]


@pytest.mark.usefixtures("acervo_privado")
def test_lei_14133_so_mencionada(gate):
    assert pres(gate, "O que diz a Lei 14.133/2021?")[0][0] == "apenas_mencionada"
    assert gate.reason("O que diz a Lei 14.133/2021?")


@pytest.mark.usefixtures("acervo_privado")
def test_lei_municipal_7919_reconhecida(gate):
    assert pres(gate, "Lei Municipal de Cascavel 7.919") == [("integral", ("CAS-LEI-7919-2026",))]


@pytest.mark.usefixtures("acervo_privado")
def test_lc_139_federal_nao_vira_municipal(gate):
    assert pres(gate, "Lei Complementar 139/2011")[0][0] != "integral"
    assert pres(gate, "Lei Complementar municipal 139 de Cascavel") == [("integral", ("CAS-LC-139",))]


def test_lei_8050_ausente(gate):
    assert pres(gate, "Lei 8.050/2026 de Cascavel")[0][0] == "ausente"
