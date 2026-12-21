"""Metadados jurídicos heurísticos: esfera, hierarquia, vigência, súmula vinculante x comum.

AVISO: são sinalizadores baseados em marcas do próprio texto (ex.: "(Revogado pela ...)")
e em metadados da fonte. Não resolvem antinomias nem substituem análise jurídica:
competência legislativa, lei posterior x especial, modulação de efeitos etc. exigem
revisão humana especializada. O sistema deve expor o sinal e a limitação, não decidir.
"""
from __future__ import annotations

import re

NIVEL_ROTULO = {
    1: "Constituição Federal",
    2: "Constituição estadual / Lei Orgânica / Emenda",
    3: "Lei complementar",
    4: "Lei ordinária, código, decreto-lei",
    5: "Outros atos normativos",
    9: "Jurisprudência / súmula (não é lei)",
}

CATEGORIA = {"federal": "legislação federal", "estadual": "legislação estadual", "municipal": "legislação municipal", "tribunal": "jurisprudência"}

RE_REVOGADO = re.compile(r"\((?:Revogad[oa]s?|Vetad[oa]|Expressão revogada|Vide ADI[^)]*)", re.I)
RE_ALTERADO = re.compile(r"\((?:Redação dada|Incluíd[oa]|Alterad[oa]|Renumerad[oa]|Vigência|Regulamento)", re.I)
RE_ART_REVOGADO_INTEIRO = re.compile(r"^\s*\(?(?:Revogad[oa]s?)\b", re.I)


def norm_short_name(norm) -> str:
    """Nome curto usado como prefixo de contexto do trecho indexado."""
    t = norm.titulo or norm.norm_id
    return re.sub(r"\s+", " ", t).strip()[:90]


def annotate_unit(norm, unit) -> tuple[str, list[str]]:
    """Retorna (situação, sinalizadores). Situações: vigente_sem_marca, revogado_marcado, cancelada, norma_revogada, nao_verificada."""
    flags: list[str] = []
    situacao = "vigente_sem_marca"
    txt = unit.text or ""
    if unit.kind == "sumula":
        flags.append("jurisprudencia")
        if unit.meta.get("vinculante"):
            flags.append("sumula_vinculante")
        else:
            flags.append("sumula_comum_persuasiva")
        if unit.meta.get("cancelada"):
            situacao = "cancelada"
            flags.append("cancelada_no_stj")
        if unit.meta.get("status_oficial") == "ALTERADA":
            flags.append("alterada_no_stj")
        return situacao, flags
    if (norm.revogada or "").strip().lower() in ("sim", "true", "1", "revogada"):
        situacao = "norma_revogada"
        flags.append("norma_revogada_na_fonte")
    head = txt[:200]
    if RE_ART_REVOGADO_INTEIRO.match(head) or re.match(r"^Art\.[^\n]{0,20}\(?Revogad", head, re.I):
        situacao = "revogado_marcado"
        flags.append("dispositivo_revogado")
    elif RE_REVOGADO.search(txt):
        flags.append("trecho_revogado_ou_vetado")
    if RE_ALTERADO.search(txt):
        flags.append("dispositivo_alterado")
    if norm.extra.get("ocr") or norm.extra.get("ocr_ruidoso"):
        flags.append("texto_com_ruido_ocr")
    if norm.extra.get("texto_ocr"):
        flags.append("texto_ocr")
        meta = getattr(unit, "meta", None) or {}
        c = meta.get("confianca_min")
        if meta.get("revisar") or (c is not None and c < 80):
            flags.append("texto_com_ruido_ocr")
            flags.append("revisar_transcricao")
    if norm.extra.get("extrato_de_edicao"):
        flags.append("extrato_de_diario_oficial")
    if norm.extra.get("sem_texto_integral"):
        flags.append("somente_ementa")
    if norm.esfera == "municipal" and "LOM" not in norm.norm_id:
        flags.append("vigencia_nao_verificada")
    if "LOM" in norm.norm_id:
        flags.append("consolidacao_possivelmente_desatualizada")
    return situacao, flags


def describe(norm) -> dict:
    """Contexto para o agente expor ao usuário (nunca como regra de decisão)."""
    return {
        "jurisdicao": CATEGORIA.get(norm.esfera, norm.esfera),
        "nivel_hierarquico_heuristico": NIVEL_ROTULO.get(norm.nivel, "n/d"),
        "tipo_fonte": "jurisprudência" if norm.esfera == "tribunal" else "legislação",
        "aviso": "Hierarquia e competência são indicativos; conflitos reais exigem análise jurídica humana.",
    }
