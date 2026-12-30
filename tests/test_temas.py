"""Casos sintéticos fora do gabarito da avaliação pública."""
from fastapi.testclient import TestClient

from justino.api import create_app
from justino.ingest import write_db
from justino.segment import Norm, Unit
from justino.temas import tema


def test_termos_combinam_sem_depender_da_ordem_ou_acentos():
    assert tema("DESPEJO na locação") == tema("Locacao com despejo")
    assert "locatário" in tema("Locacao com despejo")
    assert not tema("Qual é a multa?")


def test_busca_temática_exige_evidencia_e_respeita_referencia_e_filtro(tmp_path, monkeypatch):
    monkeypatch.delenv("JUSTINO_RETRIEVAL", raising=False)
    db = str(tmp_path / "base.db")
    norma = Norm("BR-LEI-999", "Lei fictícia", "lei", "federal", 1, "teste.md", numero="999")
    unidade = Unit("BR-LEI-999:art.2", norma.norm_id, "artigo", "Art. 2º", "",
                   "Art. 2º O despejo do locatário encerra a locação do imóvel pelo locador.")
    write_db([norma], [unidade], db).close()
    app = create_app(db=db, provider=None, feedback_db=str(tmp_path / "fb.db"))
    with TestClient(app, base_url="http://127.0.0.1:8000") as client:
        def perguntar(q, **extra):
            r = client.post("/api/perguntar", json={"pergunta": q, "modo": "trechos", **extra})
            r.raise_for_status()
            return r.json()

        q = "Minha tia recebeu ontem uma ordem de despejo e ficou preocupada com o aluguel."
        assert perguntar(q)["fontes"][0]["unit_id"] == unidade.unit_id
        assert perguntar(q, esferas=["municipal"])["abstem"]
        assert perguntar(q + " O que diz a Lei 998/2000?")["abstem"]
        assert perguntar("O aluguel ficou caro e vou pagar multa amanhã?")["abstem"]
