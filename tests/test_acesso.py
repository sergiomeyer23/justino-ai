"""Versão publicada (só trechos): código de acesso, limite por minuto, hosts, modo travado. Negações primeiro."""
import pytest
from fastapi.testclient import TestClient

from justino.acesso import Janela
from justino.api import create_app
from justino.llm import FakeProvider

API = "justino-api.exemplo.test"
OK = {"x-justino-codigo": "codigo-certo"}
Q = {"pergunta": "iluminação pública contribuição", "modo": "trechos"}


@pytest.fixture()
def db(corpus):
    return corpus.con.execute("PRAGMA database_list").fetchone()[2]


@pytest.fixture()
def pub(monkeypatch):
    monkeypatch.setenv("JUSTINO_PRODUCAO", "1")
    monkeypatch.setenv("JUSTINO_ACCESS_CODES", "codigo-certo, outro-codigo")
    monkeypatch.setenv("JUSTINO_ALLOWED_HOSTS", API)


def cli(db, tmp_path, **kw):
    return TestClient(create_app(db=db, feedback_db=str(tmp_path / "fb.db"), **kw), base_url=f"http://{API}")


def test_sem_codigo_nao_entra(db, tmp_path, pub):
    c = cli(db, tmp_path)
    for chamada in (lambda: c.get("/api/status"), lambda: c.post("/api/perguntar", json=Q), lambda: c.post("/api/busca", json={"q": "iluminação"}),
                    lambda: c.get("/api/unidade/CAS-LEI-1:art.1"), lambda: c.get("/api/norma/CAS-LEI-1"), lambda: c.get("/search", params={"q": "iluminação"}),
                    lambda: c.get("/answer", params={"q": "iluminação"}), lambda: c.post("/api/feedback", json={"avaliacao": "util"})):
        r = chamada()
        assert r.status_code == 401 and r.json()["erro"]["codigo"] == "acesso_negado"
        assert "iluminação" not in r.text and "CAS-LEI" not in r.text


def test_codigo_errado_nao_entra_e_resposta_igual_a_sem_codigo(db, tmp_path, pub):
    c = cli(db, tmp_path)
    sem = c.get("/api/status")
    for errado in ("codigo-cert", "CODIGO-CERTO", "codigo-certoX", "", " ", "x" * 5000, "codigo-certo,outro-codigo"):
        r = c.get("/api/status", headers={"x-justino-codigo": errado})
        assert r.status_code == 401 and r.json() == sem.json()


def test_codigo_certo_entra_e_so_trechos(db, tmp_path, pub):
    c = cli(db, tmp_path)
    st = c.get("/api/status", headers=OK).json()
    assert st["acervo"]["normas"] == 8 and st["modelo"]["configurado"] is False and st["depuracao"] is False
    assert c.get("/api/status", headers={"x-justino-codigo": "outro-codigo"}).status_code == 200
    r = c.post("/api/perguntar", json=Q, headers=OK).json()
    assert r["modo"] == "trechos" and r["resposta"] is None and r["fontes"][0]["unit_id"] == "CAS-LEI-1:art.1"
    # pedir o modo agente na versão publicada não gera texto: cai em trechos
    a = c.post("/api/perguntar", json={"pergunta": Q["pergunta"], "modo": "agente"}, headers=OK).json()
    assert a["modo"] == "trechos" and a["resposta"] is None


def test_modelo_travado_mesmo_com_provedor_e_ambiente(db, tmp_path, pub, monkeypatch):
    monkeypatch.setenv("JUSTINO_LLM", "ollama:qwen2.5:1.5b")
    c = cli(db, tmp_path, provider=FakeProvider("texto"))   # mesmo com provedor injetado e ambiente pedindo modelo, a rota não gera texto
    r = c.post("/api/perguntar", json={"pergunta": Q["pergunta"], "modo": "agente"}, headers=OK).json()
    assert r["modo"] == "trechos" and r["resposta"] is None


def test_producao_sem_codigos_configurados_fecha_tudo(db, tmp_path, monkeypatch):
    monkeypatch.setenv("JUSTINO_PRODUCAO", "1")
    monkeypatch.setenv("JUSTINO_ALLOWED_HOSTS", API)
    monkeypatch.delenv("JUSTINO_ACCESS_CODES", raising=False)
    c = cli(db, tmp_path)
    assert c.get("/api/status", headers=OK).status_code == 503
    assert c.get("/health").json() == {"status": "ok"}


def test_health_aberto_e_docs_fechados(db, tmp_path, pub):
    c = cli(db, tmp_path, debug=True)
    assert c.get("/health").json() == {"status": "ok"}
    assert c.get("/docs").status_code == 401 and c.get("/openapi.json").status_code == 401
    assert c.get("/api/status", headers=OK).json()["depuracao"] is False   # debug é recusado em produção


def test_hosts_so_o_do_servidor(db, tmp_path, pub):
    ruim = TestClient(create_app(db=db, feedback_db=str(tmp_path / "fb.db")), base_url="http://127.0.0.1:8000")
    assert ruim.get("/api/status", headers=OK).status_code == 400
    assert ruim.get("/api/status", headers={**OK, "host": "outro.exemplo.test"}).status_code == 400
    assert cli(db, tmp_path).get("/api/status", headers=OK).status_code == 200


def test_origem_estranha_recusada(db, tmp_path, pub):
    c = cli(db, tmp_path)
    r = c.post("/api/perguntar", json=Q, headers={**OK, "origin": "https://site-estranho.example"})
    assert r.status_code == 403


def test_acima_do_limite_recebe_429(db, tmp_path, pub, monkeypatch):
    monkeypatch.setenv("JUSTINO_LIMITE_CARO", "3")
    c = cli(db, tmp_path)
    assert [c.post("/api/perguntar", json=Q, headers=OK).status_code for _ in range(3)] == [200, 200, 200]
    r = c.post("/api/perguntar", json=Q, headers=OK)
    assert r.status_code == 429 and r.json()["erro"]["codigo"] == "limite_por_minuto" and int(r.headers["Retry-After"]) >= 1
    assert c.post("/api/busca", json={"q": "iluminação"}, headers=OK).status_code == 429   # busca divide o mesmo contador "caro"
    assert c.get("/api/status", headers=OK).status_code == 200                            # leitura simples tem contador próprio
    outro = c.post("/api/perguntar", json=Q, headers={"x-justino-codigo": "outro-codigo"})
    assert outro.status_code == 200                                                        # o limite é por código


def test_limite_geral_e_tentativas_erradas(db, tmp_path, pub, monkeypatch):
    monkeypatch.setenv("JUSTINO_LIMITE_GERAL", "2")
    monkeypatch.setenv("JUSTINO_LIMITE_FALHAS", "3")
    c = cli(db, tmp_path)
    assert [c.get("/api/status", headers=OK).status_code for _ in range(3)] == [200, 200, 429]
    assert [c.get("/api/status", headers={"x-justino-codigo": "palpite"}).status_code for _ in range(4)] == [401, 401, 401, 429]


def test_pergunta_nao_vai_para_os_logs(db, tmp_path, pub, caplog):
    c = cli(db, tmp_path)
    segredo = "pergunta-muito-particular-xyzzy"
    with caplog.at_level("DEBUG"):
        c.post("/api/perguntar", json={"pergunta": segredo, "modo": "trechos"}, headers=OK)
        c.post("/api/perguntar", json={"pergunta": segredo, "modo": "trechos"})   # também sem código
    assert segredo not in caplog.text


def test_local_continua_igual_sem_producao_e_sem_codigos(db, tmp_path, monkeypatch):
    for v in ("JUSTINO_PRODUCAO", "JUSTINO_ACCESS_CODES", "JUSTINO_LIMITE_CARO"):
        monkeypatch.delenv(v, raising=False)
    c = TestClient(create_app(db=db, provider=None, feedback_db=str(tmp_path / "fb.db")), base_url="http://127.0.0.1:8000")
    assert c.get("/api/status").status_code == 200
    assert all(c.post("/api/perguntar", json=Q).status_code == 200 for _ in range(30))   # sem limite local
    assert c.post("/api/perguntar", json={"pergunta": Q["pergunta"]}).status_code == 409   # modo agente sem modelo, como antes


def test_janela_deslizante():
    j = Janela()
    assert [j.permitir("a", 2, agora=t)[0] for t in (0, 1, 2)] == [True, True, False]
    assert j.permitir("a", 2, agora=61)[0] is True   # a primeira saiu da janela
    assert j.permitir("a", 0)[0] is True              # 0 = sem limite


def test_publicado_nao_oferece_nem_grava_feedback(db, tmp_path, pub):
    c = cli(db, tmp_path)
    h = {"x-justino-codigo": "codigo-certo"}
    assert c.get("/api/status", headers=h).json()["feedback"] == {"gravavel": False}
    r = c.post("/api/feedback", json={"avaliacao": "util"}, headers=h)
    assert r.status_code == 503 and r.json()["erro"]["codigo"] == "feedback_indisponivel"
    assert not (tmp_path / "fb.db").exists()
