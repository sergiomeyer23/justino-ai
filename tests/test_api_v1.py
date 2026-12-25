"""API v1 (usada pela interface web). Banco sintético; o modelo é um FakeProvider injetado SÓ aqui (o app não tem resposta simulada)."""
import json
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from justino.api import create_app
from justino.llm import FakeProvider

H = {"host": "127.0.0.1:8000"}


@pytest.fixture()
def db(corpus):
    return corpus.con.execute("PRAGMA database_list").fetchone()[2]


def client(db, tmp_path, provider=None, **kw):
    app = create_app(db=db, provider=provider, feedback_db=str(tmp_path / "fb.db"), **kw)
    return TestClient(app, base_url="http://127.0.0.1:8000")


def test_status_sem_modelo_nao_inventa_nada(db, tmp_path):
    r = client(db, tmp_path).get("/api/status").json()
    assert r["modelo"] == {"nome": None, "disponivel": None, "configurado": False, "externo": False}
    assert r["acervo"]["normas"] == 8 and r["sem_validacao_juridica"] is True and "experimental" in r["aviso"]
    assert r["acervo_atual_ate"] is None
    assert "confianca" not in json.dumps(r).lower()


def test_agente_sem_modelo_responde_409_e_trechos_funciona(db, tmp_path):
    c = client(db, tmp_path)
    e = c.post("/api/perguntar", json={"pergunta": "iluminação pública contribuição"})
    assert e.status_code == 409 and e.json()["erro"]["codigo"] == "modelo_indisponivel"
    r = c.post("/api/perguntar", json={"pergunta": "iluminação pública contribuição", "modo": "trechos"}).json()
    assert r["abstem"] is False and r["resposta"] is None
    assert r["fontes"][0]["unit_id"] == "CAS-LEI-1:art.1" and "iluminação" in r["fontes"][0]["trecho"]
    assert r["modelo"] is None and "experimental" in r["aviso"]


def test_agente_com_provider_de_teste_cita_e_valida(db, tmp_path):
    prov = FakeProvider(lambda s, u: "A contribuição para custeio da iluminação pública foi instituída. [E1]", "fake")
    r = client(db, tmp_path, prov).post("/api/perguntar", json={"pergunta": "contribuição iluminação pública"}).json()
    assert r["abstem"] is False and "[E1]" in r["resposta"]
    assert r["fontes"][0]["id"] == "E1" and r["fontes"][0]["norm_id"] == "CAS-LEI-1"
    assert r["validacao"]["aprovada"] is True and "ancoragem_lexical" not in r["validacao"]   # nenhum número que pareça confiança
    assert r["modelo"] == "fake"


def test_resposta_descartada_ainda_mostra_fontes_e_categoria(db, tmp_path):
    prov = FakeProvider(lambda s, u: "Segundo o art. 99 da Lei 5/2020, vale tudo. [E1]", "fake")
    r = client(db, tmp_path, prov).post("/api/perguntar", json={"pergunta": "contribuição iluminação pública"}).json()
    assert r["abstem"] is True and r["resposta"] is None and r["categoria_abstencao"] == "validacao"
    assert r["fontes"] and r["validacao"]["aprovada"] is False


def test_abstencao_por_norma_so_mencionada_nao_chama_o_modelo(db, tmp_path):
    prov = FakeProvider(lambda s, u: "x", "fake")
    r = client(db, tmp_path, prov).post("/api/perguntar", json={"pergunta": "O que diz a Lei 14.133?"}).json()
    assert r["abstem"] is True and r["categoria_abstencao"] == "apenas_mencionada" and prov.calls == []
    assert r["referencias_consultadas"][0]["presenca"] == "apenas_mencionada"


def test_persona_e_resposta_bruta_nunca_saem(db, tmp_path, monkeypatch):
    segredo = "SEGREDO-DE-TOM-XYZ-123 fala sempre em tom solene"
    import justino.agent as ag
    monkeypatch.setattr(ag, "PERSONA_PATH", tmp_path / "p.md")
    (tmp_path / "p.md").write_text(segredo, encoding="utf8")
    prov = FakeProvider(lambda s, u: "A contribuição para custeio da iluminação pública foi instituída. [E1]", "fake")
    c = client(db, tmp_path, prov)
    corpo = c.post("/api/perguntar", json={"pergunta": "contribuição iluminação pública"}).text
    assert "SEGREDO-DE-TOM" not in corpo and "resposta_bruta" not in corpo and "debug" not in corpo
    assert any("SEGREDO-DE-TOM" in s for s, _ in prov.calls)   # a persona chega ao modelo (tom), mas não ao navegador


def test_modelo_ocupado_devolve_429(db, tmp_path):
    espera, solta = threading.Event(), threading.Event()

    def lento(s, u):
        espera.set()
        solta.wait(10)
        return "A contribuição para custeio da iluminação pública foi instituída. [E1]"
    c = client(db, tmp_path, FakeProvider(lento, "fake"))
    corpo = {"pergunta": "contribuição iluminação pública"}
    with ThreadPoolExecutor(2) as ex:
        f1 = ex.submit(c.post, "/api/perguntar", json=corpo)
        assert espera.wait(10)
        r2 = c.post("/api/perguntar", json=corpo)
        solta.set()
        assert f1.result().status_code == 200
    assert r2.status_code == 429 and r2.json()["erro"]["codigo"] == "ocupado"


def test_concorrencia_nao_quebra_sqlite(db, tmp_path):
    c = client(db, tmp_path)

    def um(i):
        return c.post("/api/busca", json={"q": "iluminação pública contribuição" if i % 2 else "art. 5 da Constituição Federal"}).status_code
    with ThreadPoolExecutor(8) as ex:
        assert set(ex.map(um, range(40))) == {200}


def test_busca_direta_filtro_e_referencia_ausente(db, tmp_path):
    c = client(db, tmp_path)
    r = c.post("/api/busca", json={"q": "art. 5 da Constituição Federal"}).json()
    assert r["resultados"][0]["unit_id"] == "FED-CF-1988:art.5"
    f = c.post("/api/busca", json={"q": "iluminação pública", "esferas": ["federal"]}).json()
    assert all(x["esfera"] == "federal" for x in f["resultados"])
    a = c.post("/api/busca", json={"q": "Súmula 999 do STJ"}).json()
    assert a["aproximados"] is True and a["referencias"][0]["presenca"] == "ausente"
    assert c.post("/api/busca", json={"q": "iluminação", "esferas": ["marciana"]}).json()["erro"]["codigo"] == "esfera_invalida"


def test_unidade_e_norma(db, tmp_path):
    c = client(db, tmp_path)
    u = c.get("/api/unidade/FED-CF-1988:art.5").json()
    assert u["texto"].startswith("Art. 5º") and u["proxima"] == "FED-CF-1988:art.6" and u["anterior"] is None and u["link_oficial"] is None
    n = c.get("/api/norma/FED-CF-1988").json()
    assert n["total_unidades"] == 2 and n["unidades"][0]["unit_id"] == "FED-CF-1988:art.5"
    s = c.get("/api/unidade/STJ-SUM:2").json()
    assert any("cancelada" in a.lower() for a in s["avisos"])
    for rota in ("/api/unidade/NAO:existe", "/api/norma/NAO", "/api/nada"):
        r = c.get(rota)
        assert r.status_code == 404 and r.json()["erro"]["codigo"] == "nao_encontrado"


def test_validacao_e_envelope_de_erro_sem_eco_da_consulta(db, tmp_path):
    c = client(db, tmp_path)
    r = c.post("/api/perguntar", json={"pergunta": "x"})
    assert r.status_code == 422 and r.json()["erro"]["codigo"] == "pedido_invalido"
    r = c.post("/api/perguntar", json={"pergunta": "contribuição " * 80})
    assert r.status_code == 422 and "contribuição" not in r.text   # o erro não devolve a consulta
    r = c.post("/api/perguntar", json={"pergunta": "ok ok", "modo": "x"})
    assert r.status_code == 422


def test_host_e_origem(db, tmp_path):
    app = create_app(db=db, provider=None, feedback_db=str(tmp_path / "fb.db"))
    c = TestClient(app, base_url="http://127.0.0.1:8000")
    assert TestClient(app, base_url="http://evil.example").get("/api/status").status_code == 400
    ruim = c.post("/api/busca", json={"q": "iluminação"}, headers={"origin": "https://evil.example"})
    assert ruim.status_code == 403 and ruim.json()["erro"]["codigo"] == "origem_invalida"
    assert c.post("/api/busca", json={"q": "iluminação"}, headers={"origin": "http://localhost:3000"}).status_code == 200
    r = c.get("/api/status")
    assert r.headers["cache-control"] == "no-store" and r.headers["x-content-type-options"] == "nosniff" and r.headers["referrer-policy"] == "no-referrer"
    assert c.get("/docs").status_code == 404   # documentação interativa só em depuração


def test_banco_ausente_e_erro_interno_sem_pilha(tmp_path):
    c = TestClient(create_app(db=str(tmp_path / "nao.db"), provider=None), base_url="http://127.0.0.1:8000")
    r = c.get("/api/status")
    assert r.status_code == 503 and r.json()["erro"]["codigo"] == "banco_ausente" and "Traceback" not in r.text and str(tmp_path) not in r.text


def test_feedback_grava_localmente_e_valida(db, tmp_path):
    c = client(db, tmp_path)
    assert c.post("/api/feedback", json={"avaliacao": "erro", "comentario": "citou artigo errado", "unit_ids": ["CAS-LEI-1:art.1"], "abstencao": False}).json() == {"ok": True}
    row = sqlite3.connect(tmp_path / "fb.db").execute("SELECT avaliacao,comentario,unit_ids,consulta FROM feedback").fetchone()
    assert row[0] == "erro" and "errado" in row[1] and row[3] is None   # a consulta só é gravada se o cliente enviar
    assert c.post("/api/feedback", json={"avaliacao": "otimo"}).status_code == 422
    assert c.post("/api/feedback", json={"avaliacao": "util", "comentario": "x" * 1001}).status_code == 422


def test_links_oficiais_so_http(corpus, db, tmp_path):
    c = client(db, tmp_path)
    assert c.get("/api/norma/FED-LEI-8078").json()["link_oficial"] is None   # no banco sintético não há fonte


REAL = __import__("pathlib").Path(__file__).resolve().parents[1] / "data" / "justino.db"


@pytest.mark.skipif(not REAL.exists(), reason="banco real (privado, fora do git) não está nesta máquina")
def test_banco_real_busca_direta_e_sumula_cancelada(tmp_path):
    c = client(str(REAL), tmp_path)
    r = c.post("/api/busca", json={"q": "art. 5 da Constituição Federal"}).json()
    assert r["resultados"][0]["unit_id"] == "BR-CF1988:art.5" and r["resultados"][0]["direto"] is True
    s = c.post("/api/perguntar", json={"pergunta": "Súmula 528 do STJ", "modo": "trechos"}).json()
    assert s["fontes"][0]["status"]["classe"] == "sumula_cancelada" and s["fontes"][0]["status"]["gravidade"] == "critico"
    st = c.get("/api/status").json()["acervo"]
    assert st["normas"] > 0 and st["por_classe"]
    assert all(f["link_oficial"] is None or f["link_oficial"].startswith("http") for f in s["fontes"])


def _db_com_status(tmp_path):
    from conftest import make_norms_units
    from justino.ingest import write_db
    from justino.integrity import apply_to_db, apply_unit_status

    norms, units = make_norms_units()
    caminho = str(tmp_path / "status.db")
    con = write_db(norms, units, caminho)
    apply_to_db(con, norms, verif={"normas": {}})
    apply_unit_status(con)
    con.close()
    return caminho


def test_sumula_stj_sem_cancelamento_mostra_a_data_e_nao_aprova(tmp_path):
    u = client(_db_com_status(tmp_path), tmp_path).get("/api/unidade/STJ-SUM:1").json()
    assert u["status"]["rotulo"] == "Sem cancelamento no PDF do STJ de 05/12/2025"
    assert u["status"]["gravidade"] != "info"
    assert any("05/12/2025" in a for a in u["avisos"]) and not any("Vigência conferida" in a for a in u["avisos"])


def test_unidade_municipal_mostra_um_so_aviso_de_vigencia(tmp_path):
    c = client(_db_com_status(tmp_path), tmp_path)   # unidade municipal: a marca e o status dizem a mesma coisa
    avisos = c.get("/api/unidade/CAS-LEI-1:art.1").json()["avisos"]
    assert [a for a in avisos if "igência" in a] == ["Vigência não verificada. Confirme na fonte oficial se ainda vale."]


def test_no_uso_local_o_feedback_continua_oferecido(db, tmp_path):
    assert client(db, tmp_path).get("/api/status").json()["feedback"] == {"gravavel": True}


def test_artigo_inexistente_entre_varios_e_avisado(db, tmp_path):
    q = {"pergunta": "direitos básicos do consumidor, arts. 6º e 999 da Lei 8.078/1990", "modo": "trechos"}
    r = client(db, tmp_path).post("/api/perguntar", json=q).json()
    assert [a for a in r["avisos"] if "art. 999" in a and "não foi encontrado" in a], r["avisos"]
    assert not any("art. 6" in a for a in r["avisos"])
