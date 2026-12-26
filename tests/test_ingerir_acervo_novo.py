"""Adaptador do acervo federal novo (normas.leg.br) — Fase 5, baseline."""
import importlib.util
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "ingerir_acervo_novo", RAIZ / "scripts" / "ingerir_acervo_novo.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

FRONT = ('titulo: "Código de Defesa do Consumidor (Lei 8.078/1990)" tipo: Lei Ordinária '
         'numero: "8078" data: 1990-09-11 fonte: https://exemplo.invalid/cdc '
         'baixado_em: 2026-12-25 versao_texto: texto oficial do normas.leg.br coletado em 2026-12-25')


def test_frontmatter_tipo_sem_aspas_nao_perde_numero():
    # regressão: o parser antigo parava em "Lei" e perdia numero/data/fonte
    fm = mod.parse_frontmatter_novo(FRONT)
    assert fm["tipo"] == "Lei Ordinária"
    assert fm["numero"] == "8078"
    assert fm["data"] == "1990-09-11"
    assert mod.norm_id_de(fm) == ("BR-LEI-8078", 4)


def test_norm_id_padrao_do_acervo_original():
    assert mod.norm_id_de({"tipo": "Constituição", "numero": ""}) == ("BR-CF1988", 1)
    assert mod.norm_id_de({"tipo": "Lei Complementar", "numero": "123"}) == ("BR-LC-123", 3)
    assert mod.norm_id_de({"tipo": "Decreto-Lei", "numero": "2848"}) == ("BR-DL-2848", 4)


def test_segmenta_e_descarta_metadado_do_documento(tmp_path):
    p = tmp_path / "cdc.md"
    p.write_text(FRONT + "\n"
                 "P_6140 Autor Exemplo 5 5 2025-11-21T19:59:00Z 2026-09-28T14:57:00Z 31 13916\n"
                 "LEI Nº 8.078, DE 11 DE SETEMBRO DE 1990\n"
                 "Art. 1º O presente código estabelece normas de proteção do consumidor.\n"
                 "Art. 49. O consumidor pode desistir do contrato, no prazo de 7 dias.\n",
                 encoding="utf8")
    norm, units, lixo = mod.segmentar_arquivo(p)
    assert norm.norm_id == "BR-LEI-8078"
    assert lixo == 1
    ids = [u.unit_id for u in units]
    assert "BR-LEI-8078:art.49" in ids
    assert all("Autor Exemplo" not in u.text for u in units)  # metadado não vira texto citável
    assert norm.extra["vigencia"] == "nao_verificada"  # presença não prova vigência


def test_norma_sem_artigos_e_sinalizada(tmp_path):
    p = tmp_path / "cheque.md"
    p.write_text('titulo: "Lei do Cheque (Lei 7.357/1985)" tipo: Lei Ordinária numero: "7357" '
                 'data: 1985-09-02 fonte: https://exemplo.invalid baixado_em: 2026-12-25 '
                 'versao_texto: texto oficial\n'
                 "Texto corrido sem marcacao de artigo reconhecivel pelo segmentador.\n",
                 encoding="utf8")
    norm, units, _ = mod.segmentar_arquivo(p)
    assert norm.extra.get("sem_artigos_reconhecidos") is True
    assert [u.kind for u in units] == ["cabecalho"]


def test_build_gera_banco_buscavel(tmp_path):
    d = tmp_path / "acervo"
    d.mkdir()
    (d / "cdc.md").write_text(FRONT + "\nArt. 49. O consumidor pode desistir do contrato, "
                              "no prazo de 7 dias a contar da assinatura.\n", encoding="utf8")
    stats = mod.build(str(d), str(tmp_path / "t.db"))
    assert stats["normas"] == 1 and stats["artigos"] == 1 and stats["trechos"] >= 1
    assert len(stats["hash_acervo"]) == 64
