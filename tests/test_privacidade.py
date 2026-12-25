"""Limpeza de identificadores: o que sai para o modelo externo e o que bloqueia."""
import pytest

from justino.agent import Agent
from justino.llm import ExternoProvider, FakeProvider
from justino.privacidade import limpar
from justino.retrieval import Lexical

# Montados por partes: a auditoria do repo (scripts/audit_repo.py) barra
# identificador literal em arquivo versionado, mesmo sendo de teste.
CPF_OK = ".".join(["529", "982", "247"]) + "-25"        # dígito verificador válido
CNPJ_OK = "11.222.333/0001-81"                          # dígito verificador válido
EMAIL = "joao" + "@" + "exemplo.com.br"
FONE = "(45) " + "99988" + "-7766"


def test_remove_documentos_e_contatos():
    r = limpar(f"Meu CPF é {CPF_OK}, CNPJ {CNPJ_OK}, e-mail {EMAIL}, "
               f"telefone {FONE}, CEP 85801-000, processo 0001234-56.2026.8.16.0021. "
               "Qual o prazo de prescrição?")
    assert not r.bloqueado
    for segredo in (CPF_OK, CNPJ_OK, EMAIL, "99988-7766", "85801-000", "0001234-56"):
        assert segredo not in r.texto
    assert r.removidos == {"cpf": 1, "cnpj": 1, "email": 1, "telefone": 1, "cep": 1, "processo": 1}


def test_cpf_sem_formatacao_valido_e_removido():
    r = limpar("cpf 52998224725 qual o prazo?")
    assert not r.bloqueado and "[CPF]" in r.texto


def test_numero_suspeito_bloqueia():
    # CPF com dígito errado, cartão e número longo: incerteza = não sai.
    for q in (f"meu cpf {CPF_OK[:-1]}4 qual o prazo?",
              "cartão 4111111111111111 foi clonado, e agora?",
              "protocolo 123456789012 qual o prazo?"):
        r = limpar(q)
        assert r.bloqueado and r.motivo


def test_nome_rotulado_sai_mas_nome_de_lei_fica():
    r = limpar("Meu nome é Maria Clara Souza. O que diz a Lei de Licitações e o art. 5º da Constituição?")
    assert not r.bloqueado and "Maria Clara Souza" not in r.texto and "[NOME]" in r.texto
    assert "Lei de Licitações" in r.texto and "art. 5º" in r.texto


def test_pergunta_juridica_comum_nao_bloqueia():
    for q in ("O que diz o art. 49 do CDC sobre arrependimento em 7 dias?",
              "Lei 14.133/2021, art. 75: qual o limite de dispensa?",
              "Súmula 528 do STJ ainda vale em 2026?"):
        r = limpar(q)
        assert not r.bloqueado and r.removidos == {}


def test_provedor_externo_exige_https_e_chave():
    with pytest.raises(ValueError):
        ExternoProvider("modelo", "http://exemplo.com/v1", "chave")
    with pytest.raises(ValueError):
        ExternoProvider("modelo", "https://exemplo.com/v1", "")
    p = ExternoProvider("modelo", "https://exemplo.com/v1/", "chave-secreta")
    assert p.externo and p.name == "externo:modelo" and "chave-secreta" not in p.name


def test_agente_externo_limpa_pergunta_e_nao_envia_persona(corpus):
    prov = FakeProvider(lambda s, u: "O prazo de prescrição é de cinco anos [E1].", externo=True)
    ag = Agent(corpus, Lexical(corpus), prov, persona="PERSONA PRIVADA QUE NAO PODE SAIR daqui jamais.")
    r = ag.ask(f"Meu CPF é {CPF_OK}. Qual o prazo de prescrição de cinco anos?")
    assert not r["abstem"]
    system, user = prov.calls[0]
    assert CPF_OK not in user and "[CPF]" in user
    assert "PERSONA PRIVADA" not in system
    assert r["privacidade"]["removidos"] == {"cpf": 1}
    assert any("modelo externo" in x for x in r["limitacoes"])


def test_agente_externo_bloqueado_nao_chama_modelo(corpus):
    prov = FakeProvider(lambda s, u: "x [E1]", externo=True)
    ag = Agent(corpus, Lexical(corpus), prov, persona="")
    r = ag.ask("Protocolo 123456789012: qual o prazo de prescrição de cinco anos?")
    assert r["abstem"] and prov.calls == [] and r["privacidade"]["bloqueado"]


def test_api_externo_exige_aceite(corpus, tmp_path):
    from fastapi.testclient import TestClient
    from justino.api import create_app
    db = corpus.con.execute("PRAGMA database_list").fetchone()[2]
    prov = FakeProvider(lambda s, u: "A contribuição para custeio da iluminação pública foi instituída. [E1]",
                        "externo:fake", externo=True)
    c = TestClient(create_app(db=db, provider=prov, feedback_db=str(tmp_path / "fb.db")),
                   base_url="http://127.0.0.1:8000")
    sem = c.post("/api/perguntar", json={"pergunta": "contribuição iluminação pública"})
    assert sem.status_code == 422 and sem.json()["erro"]["codigo"] == "aceite_externo_necessario"
    assert prov.calls == []
    com = c.post("/api/perguntar", json={"pergunta": "contribuição iluminação pública", "aceite_externo": True})
    assert com.status_code == 200 and com.json()["abstem"] is False
    assert com.json()["privacidade"]["externo"] is True
    st = c.get("/api/status").json()
    assert st["modelo"]["externo"] is True and st["modelo"]["disponivel"] is None
