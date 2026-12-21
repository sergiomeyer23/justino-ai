"""Resposta extrativa com citações, avisos de vigência e abstenção.

Não gera texto novo: devolve trechos literais das unidades recuperadas. Assim toda afirmação tem fonte por construção
(isto é propriedade do desenho, NÃO prova de que a resposta esteja juridicamente correta nem completa).
Se não houver evidência suficiente, o sistema declara a limitação em vez de responder.
"""
from __future__ import annotations

import re
import unicodedata

from . import refs as R
from .integrity import AVISO_POR_CLASSE, unit_legal_status, warnings_for
from .legal import describe
from .presence import NormResolver, Resolucao, sumula_presence
from .refs import load_aliases
from .retrieval import Corpus, Hit, query_tokens


def _n(s: str) -> str:
    return unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()


def _stems(text: str) -> set[str]:
    return {_n(t)[:5] for t in re.findall(r"[\wÀ-ÿ]+", text) if len(t) > 2}


def coverage(q: str, text: str) -> float:
    """Fração dos termos da pergunta (sem stopwords) presentes no texto (comparação por radical de 5 letras)."""
    qs = {_n(t)[:5] for t in query_tokens(q)}
    return len(qs & _stems(text)) / len(qs) if qs else 0.0


class Gate:
    """Verificações estruturais baratas (heurísticas, não decisão jurídica).

    Para cada norma ou súmula citada na pergunta, diz se está no acervo (integral/parcial), se é só
    mencionada por outros documentos, ou se está ausente. Abstém quando o que a pergunta cita não está
    disponível: uma norma só mencionada NÃO tem o conteúdo no acervo.
    """

    def __init__(self, corpus: Corpus, aliases: list | None = None):
        self.c = corpus
        self.aliases = aliases if aliases is not None else load_aliases()
        self.resolver = NormResolver(corpus.con)

    def check(self, q: str, hits: list[Hit] | None = None) -> dict:
        parsed = R.parse(q, self.aliases)
        refs_out: list[Resolucao] = [sumula_presence(self.c.con, s) for s in parsed.sumulas]
        refs_out += [self.resolver.resolve(n) for n in parsed.normas]
        motivo = None
        for r in refs_out:
            if r.presenca == "ausente":
                motivo = f"{r.referencia} não consta do acervo ({r.observacao})."
                break
            if r.presenca == "apenas_mencionada":
                motivo = (f"{r.referencia} não está no acervo como documento; é apenas citada em {r.n_mencoes} trecho(s) de outras normas, "
                          "o que não permite dizer o que ela estabelece.")
                break
        return {"referencias": [r.as_dict() for r in refs_out], "motivo": motivo,
                "artigos": [a.bruto for a in parsed.artigos]}

    def reason(self, q: str, hits: list[Hit] | None = None) -> str | None:
        return self.check(q, hits)["motivo"]


def unit_warnings(u: dict, st: dict | None) -> list[str]:
    """Avisos de uma unidade (situação na fonte, marcas do texto e status jurídico). Usado pela resposta e pela API."""
    warn = []
    flags = u["flags"] or "[]"
    if u["situacao"] in ("cancelada", "revogado_marcado", "norma_revogada"):
        warn.append(f"ATENÇÃO: situação registrada na fonte = {u['situacao']}.")
    if "alterada_no_stj" in flags:
        warn.append("Súmula marcada como ALTERADA no STJ; confira a redação vigente.")
    if "dispositivo_alterado" in flags:
        warn.append("Dispositivo com marca de alteração por norma posterior; confira a redação vigente.")
    if "texto_com_ruido_ocr" in flags:
        warn.append("Texto com ruído de OCR; confira o documento oficial.")
    if "trecho_revogado_ou_vetado" in flags:
        warn.append("Dispositivo contém trecho marcado como revogado ou vetado; confira a redação vigente.")
    # quando a norma já lista as emendas não integradas, esse aviso (mais completo) vem de warnings_for
    if "consolidacao_possivelmente_desatualizada" in flags and not ((st or {}).get("marcadores") or {}).get("emendas_nao_consolidadas"):
        warn.append("Consolidação possivelmente desatualizada; confira se há emendas posteriores.")
    if "somente_ementa" in flags:
        warn.append("Só a ementa está disponível; o texto integral não foi transcrito.")
    if "vigencia_nao_verificada" in flags:
        warn.append(AVISO_POR_CLASSE["vigencia_nao_verificada"])   # mesmo texto do status: aparece uma vez só
    for w in warnings_for(st):
        if w not in warn:
            warn.append(w)
    return warn


def answer(corpus: Corpus, q: str, hits: list[Hit], gate: Gate | None = None, min_cov: float | None = None, top_n: int = 3) -> dict:
    chk = gate.check(q, hits) if gate else {"referencias": [], "motivo": None}
    reason = chk["motivo"]
    cites = []
    for h in hits[:top_n]:
        u = corpus.unit(h.unit_id)
        if not u:
            continue
        st = unit_legal_status(corpus.con, u["unit_id"])
        warn = unit_warnings(u, st)
        cites.append({"unit_id": u["unit_id"], "norma": u["norma"], "rotulo": u["label"], "trecho": u["text"][:700], "avisos": warn,
                      "status_juridico": ({k: st[k] for k in ("classe", "vigencia", "fonte", "verificado_em")} if st else None), "contexto": describe_unit(u)})
    abstain = reason is not None
    if not abstain and min_cov is not None and cites:
        abstain = coverage(q, cites[0]["trecho"] + " " + cites[0]["norma"]) < min_cov
        if abstain:
            reason = "Os trechos recuperados cobrem pouco da pergunta; não há evidência suficiente no acervo."
    if not cites:
        abstain, reason = True, reason or "Nada recuperado."
    return {"pergunta": q, "abstem": abstain, "motivo_abstencao": reason, "status_referencias": chk["referencias"],
            "citacoes": [] if abstain else cites,
            "aviso": "Resposta extrativa, não é parecer jurídico. Revisão por profissional habilitado necessária."}


def describe_unit(u: dict) -> dict:
    class N:  # adapta para legal.describe sem reabrir a norma
        esfera, nivel = u["esfera"], u["nivel"]
    return describe(N)
