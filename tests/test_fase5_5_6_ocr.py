"""Fase 5, tarefa 5.6: detectores de ruído, fila priorizada, CER e trilha."""
import json
from pathlib import Path

import pytest

from justino import ruido

RAIZ = Path(__file__).resolve().parent.parent


def test_detectores_acham_o_ruido_conhecido():
    ach = {a["detector"]: a["ocorrencias"] for a in ruido.detectar(
        "Art. l97. Constranger alguém\nArt . 1º O cheque contém ‘’cheque’’\n"
        "###LEI-007357@@@ texto � Ã©")
    }
    assert ach["artigo_letra_no_numero"] == 1
    assert ach["artigo_espaco_ponto"] == 1
    assert ach["aspas_duplicadas"] == 2  # abertura e fechamento
    assert ach["marcador_conversao"] >= 1
    assert ach["caractere_substituicao"] == 1
    assert ach["mojibake"] == 1


def test_texto_limpo_sem_achado_relevante():
    assert ruido.detectar("Art. 5º Todos são iguais perante a lei, sem distinção.") == []


def test_numero_suspeito_sem_falso_positivo():
    assert ruido.numeros_suspeitos("o salário mínimo e o prazo de 30 dias") == []
    assert ruido.numeros_suspeitos("de 7 de julho de l995") == ["l995"]
    assert ruido.numeros_suspeitos("prazo de 1O dias") == ["1O dias"]


def test_cer():
    assert ruido.cer("Art. 197", "Art. l97")["cer"] == pytest.approx(1 / 8)
    assert ruido.cer("mesmo  texto", "mesmo texto")["cer"] == 0.0
    with pytest.raises(ValueError):
        ruido.cer("", "x")


def test_prioridade_conta_aberta_e_sem_artigos_pesa():
    base = dict(achados=[], chars=100, aparicoes_busca=0,
                esperada_em_avaliacao=0, nivel=4, prazos_valores=0,
                numeros_suspeitos_qtd=0)
    assert ruido.pontuar(sem_artigos=True, **base)["total"] > \
        ruido.pontuar(sem_artigos=False, **base)["total"]
    p = ruido.pontuar(sem_artigos=False, **{**base, "aparicoes_busca": 2})
    assert p["parcelas"]["busca"] == 6


def test_correcao_exige_aprovacao_e_trilha_completa():
    item = {"unit_id": "BR-LEI-7357:cab", "hash_texto": "abc"}
    with pytest.raises(ValueError):
        ruido.registrar_correcao(item, texto_corrigido="Art. 1º",
                                 fonte="normas.leg.br", motor="manual",
                                 data="2026-12-26", revisor="Sérgio",
                                 aprovado=False)
    with pytest.raises(ValueError):
        ruido.registrar_correcao(item, texto_corrigido="Art. 1º",
                                 fonte="", motor="manual", data="2026-12-26",
                                 revisor="Sérgio", aprovado=True)
    ok = ruido.registrar_correcao(item, texto_corrigido="Art. 1º",
                                  fonte="normas.leg.br", motor="manual",
                                  data="2026-12-26", revisor="Sérgio",
                                  aprovado=True)
    assert ok["estado"] == "corrigido"
    assert ok["trilha"]["hash_original"] == "abc"
    assert ok["trilha"]["hash_corrigido"] != "abc"


def test_fila_versionada_ordenada_com_trilha_pendente():
    fila = json.loads((RAIZ / "config/fila_ocr.json").read_text(encoding="utf8"))
    itens = fila["fila"]
    assert itens and itens[0]["unit_id"] == "BR-LEI-7357:cab"
    totais = [i["prioridade"]["total"] for i in itens]
    assert totais == sorted(totais, reverse=True)
    assert all(i["estado"] == "aguardando_revisao" and i["trilha"] is None
               for i in itens)
    amostra = json.loads(
        (RAIZ / "config/amostra_ocr_fase5.json").read_text(encoding="utf8"))
    assert all("cer_armazenado_x_fonte" in i or "erro" in i
               for i in amostra["itens"])
