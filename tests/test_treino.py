"""Treino da personalidade: dataset validado, licença comercial e persona pública no prompt."""
import json
from pathlib import Path

import pytest

from justino.agent import Agent
from justino.llm import FakeProvider
from justino.persona import PERSONA_PUBLICA
from justino.retrieval import Lexical
from justino.treino import gerar_dataset, licenca_ok, validar_exemplo

RAIZ = Path(__file__).resolve().parent.parent
BOM = {"pergunta": "Posso devolver compra da internet?", "evidencias": ["Art. 49. Prazo de 7 dias."],
       "resposta": "Pode, em até 7 dias do recebimento [E1].", "fonte": "sintetico", "licenca": "propria-sintetica"}


def test_exemplo_bom_e_semente_passam(tmp_path):
    assert validar_exemplo(BOM) == []
    m = gerar_dataset(RAIZ / "treino" / "exemplos-semente.jsonl", tmp_path / "d.jsonl")
    assert m["exemplos"] == 3 and m["abstencoes"] == 1 and len(m["sha256"]) == 64
    linhas = [json.loads(l) for l in (tmp_path / "d.jsonl").read_text(encoding="utf8").splitlines()]
    assert linhas[0]["messages"][0]["content"] == PERSONA_PUBLICA


def test_licenca_nao_comercial_barra():
    assert licenca_ok("apache-2.0") and licenca_ok("MIT")
    for ruim in ("qwen-research", "cc-by-nc-4.0", "", None, "uso academico"):
        assert not licenca_ok(ruim)
    assert validar_exemplo({**BOM, "licenca": "cc-by-nc-4.0"})


def test_sem_citacao_ou_citacao_inventada_barra():
    assert validar_exemplo({**BOM, "resposta": "Pode devolver sim."})
    assert validar_exemplo({**BOM, "resposta": "Pode, em 7 dias [E9]."})
    assert validar_exemplo({**BOM, "evidencias": [], "resposta": "NÃO HÁ EVIDÊNCIA SUFICIENTE [E1]."})
    assert validar_exemplo({**BOM, "evidencias": [], "resposta": "NÃO HÁ EVIDÊNCIA SUFICIENTE."}) == []


def test_dado_pessoal_no_exemplo_barra():
    email = "joao" + "@" + "exemplo.com.br"
    assert validar_exemplo({**BOM, "pergunta": f"Meu e-mail é {email}, posso devolver?"})


def test_lote_com_um_ruim_reprova_inteiro(tmp_path):
    entrada = tmp_path / "e.jsonl"
    entrada.write_text(json.dumps(BOM) + "\n" + json.dumps({**BOM, "licenca": "cc-by-nc-4.0"}) + "\n", encoding="utf8")
    with pytest.raises(ValueError):
        gerar_dataset(entrada, tmp_path / "d.jsonl")


def test_persona_publica_vai_para_externo_e_privada_nao(corpus):
    prov = FakeProvider(lambda s, u: "O prazo de prescrição é de cinco anos [E1].", externo=True)
    ag = Agent(corpus, Lexical(corpus), prov, persona="PERSONA PRIVADA QUE NAO PODE SAIR daqui jamais.")
    r = ag.ask("Qual o prazo de prescrição de cinco anos?")
    assert not r["abstem"]
    system, _ = prov.calls[0]
    assert "professor paciente" in system and "PERSONA PRIVADA" not in system
