"""Resposta extrativa com citações, avisos de vigência e abstenção.

Não gera texto novo: devolve trechos literais das unidades recuperadas. Assim toda afirmação tem fonte por construção
(isto é propriedade do desenho, NÃO prova de que a resposta esteja juridicamente correta nem completa).
Se não houver evidência suficiente, o sistema declara a limitação em vez de responder.
"""
from __future__ import annotations

import re
import unicodedata

from .legal import describe
from .retrieval import Corpus, Hit, query_tokens, structured_refs


def _n(s: str) -> str:
    return unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()


def _stems(text: str) -> set[str]:
    return {_n(t)[:5] for t in re.findall(r"[\wÀ-ÿ]+", text) if len(t) > 2}


def coverage(q: str, text: str) -> float:
    """Fração dos termos da pergunta (sem stopwords) presentes no texto (comparação por radical de 5 letras)."""
    qs = {_n(t)[:5] for t in query_tokens(q)}
    return len(qs & _stems(text)) / len(qs) if qs else 0.0


RE_LEI = re.compile(r"\bLei(?:\s+Complementar|\s+Municipal|\s+Estadual|\s+Ordin[áa]ria)?\s*(?:n[º°o.]*\s*)?(\d{1,2}\.?\d{3})\b", re.I)


class Gate:
    """Verificações estruturais baratas (heurísticas, não decisão jurídica)."""

    def __init__(self, corpus: Corpus):
        self.c = corpus
        self.titulos = " ".join(_n(t or "") .replace(".", "") for (t,) in corpus.con.execute("SELECT titulo FROM norms"))
        self.units = {r[0] for r in corpus.con.execute("SELECT unit_id FROM units WHERE kind='sumula'")}

    def reason(self, q: str, hits: list[Hit]) -> str | None:
        refs = structured_refs(q)
        for n in refs["sumulas"]:
            uid = ("STF-SV:" if refs["vinculante"] else "STJ-SUM:") + str(n)
            if uid not in self.units:
                return f"A súmula {'vinculante ' if refs['vinculante'] else ''}{n} não consta do acervo (STJ vai até a 676; STF-SV segundo o acervo)."
        top_text = " ".join(self.c.unit(h.unit_id)["text"] for h in hits[:3] if self.c.unit(h.unit_id)).replace(".", "")
        for m in RE_LEI.finditer(q):
            num = m.group(1).replace(".", "")
            if num not in self.titulos and num not in top_text:
                return f"A Lei {m.group(1)} não consta do acervo e não é mencionada nos trechos mais próximos."
        return None


def answer(corpus: Corpus, q: str, hits: list[Hit], gate: Gate | None = None, min_cov: float | None = None, top_n: int = 3) -> dict:
    reason = gate.reason(q, hits) if gate else None
    cites = []
    for h in hits[:top_n]:
        u = corpus.unit(h.unit_id)
        if not u:
            continue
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
        if "somente_ementa" in flags:
            warn.append("Só a ementa está disponível; o texto integral não foi transcrito.")
        if "vigencia_nao_verificada" in flags:
            warn.append("Vigência não verificada contra a fonte oficial.")
        cites.append({"unit_id": u["unit_id"], "norma": u["norma"], "rotulo": u["label"], "trecho": u["text"][:700], "avisos": warn, "contexto": describe_unit(u)})
    abstain = reason is not None
    if not abstain and min_cov is not None and cites:
        abstain = coverage(q, cites[0]["trecho"] + " " + cites[0]["norma"]) < min_cov
        if abstain:
            reason = "Os trechos recuperados cobrem pouco da pergunta; não há evidência suficiente no acervo."
    if not cites:
        abstain, reason = True, reason or "Nada recuperado."
    return {"pergunta": q, "abstem": abstain, "motivo_abstencao": reason, "citacoes": [] if abstain else cites,
            "aviso": "Resposta extrativa, não é parecer jurídico. Revisão por profissional habilitado necessária."}


def describe_unit(u: dict) -> dict:
    class N:  # adapta para legal.describe sem reabrir a norma
        esfera, nivel = u["esfera"], u["nivel"]
    return describe(N)
