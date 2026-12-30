"""Integração sem rede nem dependência dos pesos reais."""
import numpy as np

from justino import semantica
from justino.api import Backend
from justino.ingest import write_db
from justino.segment import Norm, Unit


def banco(tmp_path):
    db = str(tmp_path / "base.db")
    norma = Norm("BR-LEI-999", "Lei fictícia", "lei", "federal", 1, "teste.md", numero="999")
    unidades = [Unit(f"{norma.norm_id}:art.{i}", norma.norm_id, "artigo", f"Art. {i}º", "", texto)
                for i, texto in enumerate(["Conservação predial", "Resgate marítimo"], 1)]
    write_db([norma], unidades, db).close()
    return db


def test_indice_rejeita_outro_acervo(tmp_path, caplog):
    db = banco(tmp_path)
    pasta = tmp_path / "e5"
    pasta.mkdir()
    np.savez(pasta / "indice.npz", assinatura="outra", matriz=np.zeros((2, 384)))
    assert semantica.carregar(db, semantica.Corpus(db)) is None
    assert "incompatível" in caplog.text


def test_hibrida_filtra_e_preserva_consulta_direta(tmp_path, monkeypatch):
    class ModeloTeste:
        def __init__(self, *args, **kwargs):
            pass

        def vetores(self, textos):
            return np.eye(384, dtype=np.float32)[[int("Resgate" in t or t.startswith("query: ")) for t in textos]]

    monkeypatch.delenv("JUSTINO_RETRIEVAL", raising=False)
    monkeypatch.setattr(semantica, "Modelo", ModeloTeste)
    monkeypatch.setattr(semantica, "ARQUIVOS", {})
    db = banco(tmp_path)
    semantica.preparar(db)
    estado = Backend(db=db, provider=None).estado()
    q = "Socorro no mar aberto"
    hits, foco, score = estado.buscar(q, 2, None)
    assert hits[0].unit_id.endswith(":art.2")
    assert score == 1 and not foco
    assert not estado.buscar(q, 2, ["municipal"])[0]
    hits, _, score = estado.buscar("artigo 1 da Lei 999", 2, None)
    assert hits[0].unit_id.endswith(":art.1") and score is None


def test_similaridade_nao_supera_ausencia_ou_nome_sem_apoio(tmp_path):
    from justino.answer import Gate, answer
    from justino.retrieval import Hit

    corpus = semantica.Corpus(banco(tmp_path))
    gate = Gate(corpus)
    hits = [Hit("BR-LEI-999:art.2", 1)]

    def recusa(q, score):
        return answer(corpus, q, hits, gate, min_cov=0.35, similaridade=score)["abstem"]

    relato = "Preciso de ajuda no oceano aberto"
    assert recusa(relato, 0.8)
    assert not recusa(relato, 0.9)
    assert recusa(relato + " perto de Atlântida", 0.9)
    assert recusa(relato + " conforme Lei 998/2000", 0.9)
