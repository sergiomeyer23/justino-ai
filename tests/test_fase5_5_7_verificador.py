"""Fase 5.7: verificador de afirmações por frase, atrás de flag desligada."""
import json
from pathlib import Path

from justino.agent import Evidence
from justino.verificador import dividir_frases, ligado, verificar_frase, verificar_resposta

ROOT = Path(__file__).resolve().parent.parent
CLT477 = Evidence("E1", "BR-DL-5452:art.477", "CLT", "art. 477",
                  "o pagamento dos valores constantes do instrumento de rescisão deverão ser "
                  "efetuados até dez dias contados a partir do término do contrato", [], None)
CDC49 = Evidence("E2", "BR-LEI-8078:art.49", "CDC", "art. 49",
                 "O consumidor pode desistir do contrato, no prazo de 7 dias a contar do "
                 "recebimento do produto, sempre que a contratação ocorrer fora do estabelecimento comercial", [], None)


def test_flag_desligada_por_padrao(monkeypatch):
    monkeypatch.delenv("JUSTINO_VERIFICADOR", raising=False)
    assert ligado() is False
    monkeypatch.setenv("JUSTINO_VERIFICADOR", "1")
    assert ligado() is True


def test_erros_reais_sao_removidos():
    assert not verificar_frase("A empresa tem até 10 dias úteis para pagar a rescisão. [E1]", [CLT477])["manter"]
    assert not verificar_frase("Você recebe indenização por tempo de serviço. [E1]", [CLT477])["manter"]
    fgts = Evidence("E1", "BR-LEI-8036:art.18", "Lei do FGTS", "art. 18",
                    "depositará importância igual a quarenta por cento dos depósitos da conta vinculada", [], None)
    r = verificar_frase("A multa é de 40% e outra multa de 40% por fora. [E1]", [fgts])
    assert not r["manter"] and any("duplicado" in m for m in r["motivos"])


def test_citacao_errada_ou_inexistente_derruba():
    assert not verificar_frase("O pagamento da rescisão é em até dez dias. [E2]", [CLT477, CDC49])["manter"]
    assert not verificar_frase("O pagamento da rescisão é em até dez dias. [E9]", [CLT477])["manter"]
    assert not verificar_frase("O pagamento da rescisão é em até dez dias.", [CLT477])["manter"]


def test_frase_boa_fica_e_ruim_sai():
    resp = ("O pagamento dos valores da rescisão deve ser efetuado até dez dias do término do contrato. [E1] "
            "Você também ganha indenização por tempo de serviço em dobro. [E1]")
    r = verificar_resposta(resp, [CLT477])
    assert r["removidas"] == 1 and not r["cai_para_so_trechos"]
    assert "indenização" not in r["texto"] and "[E1]" in r["texto"]


def test_sobrando_pouco_cai_para_so_trechos():
    r = verificar_resposta("Você ganha indenização por tempo de serviço em dobro. [E1]", [CLT477])
    assert r["cai_para_so_trechos"] is True and r["texto"] == ""


def test_dividir_frases_gruda_citacao():
    assert dividir_frases("Um fato. [E1] Outro fato. [E2]") == ["Um fato. [E1]", "Outro fato. [E2]"]


def test_dataset_versionado_e_medicao():
    itens = [json.loads(l) for l in (ROOT / "eval/dataset/fase5_afirmacoes.jsonl").read_text(encoding="utf8").splitlines()]
    assert len(itens) == 60
    assert {i["classe"] for i in itens} == {"sustentada", "nao_sustentada", "contradita"}
    assert all(i["revisor"] == "pendente" for i in itens)
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    from avaliar_verificador import medir
    r = medir()
    assert r["total"] == 60 and r["frases_boas_derrubadas_a_toa"] == 0
    assert r["remocao"]["revocacao"] >= 0.9
