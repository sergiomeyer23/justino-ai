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


def coverage(q: str, text: str, cobertos: set[str] = frozenset()) -> float:
    """Fração dos termos da pergunta (sem stopwords) presentes no texto (comparação por radical de 5 letras).
    `cobertos`: radicais já atendidos sem aparecer no texto (ver Gate.termos_citados)."""
    qs = {_n(t)[:5] for t in query_tokens(q)}
    return len(qs & (_stems(text) | cobertos)) / len(qs) if qs else 0.0


class Gate:
    """Verificações estruturais baratas (heurísticas, não decisão jurídica).

    Para cada norma ou súmula citada na pergunta, diz se está no acervo (integral/parcial), se é só
    mencionada por outros documentos, ou se está ausente. Abstém quando o que a pergunta cita não está
    disponível: uma norma só mencionada NÃO tem o conteúdo no acervo.
    """

    def __init__(self, corpus: Corpus, aliases: list | None = None, lexicon=None):
        self.c = corpus
        self.aliases = aliases if aliases is not None else load_aliases()
        self.resolver = NormResolver(corpus.con)
        # Fase 5.2 (flag, desligado por padrão): com léxico, a frase leiga conta
        # como coberta quando o termo legal dela aparece no trecho — senão a
        # busca acha o trecho certo e o Gate abstém por vocabulário diferente.
        self.lexicon = lexicon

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
        motivo = motivo or self._artigo_ausente(parsed)
        return {"referencias": [r.as_dict() for r in refs_out], "motivo": motivo,
                "artigos": [a.bruto for a in parsed.artigos], "avisos": self._artigos_ausentes(parsed)[0]}

    def reason(self, q: str, hits: list[Hit] | None = None) -> str | None:
        return self.check(q, hits)["motivo"]

    def _citadas(self, parsed: R.Parsed) -> tuple[list[tuple[R.NormRef, Resolucao]], list[tuple[R.ArtRef, Resolucao]]]:
        """Normas da pergunta que o acervo tem, sem ambiguidade, e os artigos ligados a elas (mesma regra da busca direta)."""
        normas = [(n, r) for n in parsed.normas
                  if (r := self.resolver.resolve(n)).presenca in ("integral", "parcial") and r.norm_ids and not r.ambigua]
        por_span = {n.span: r for n, r in normas}
        arts = []
        for a in parsed.artigos:
            r = por_span.get(a.norma.span) if a.norma else (normas[0][1] if len(normas) == 1 else None)
            if r:
                arts.append((a, r))
        return normas, arts

    def _artigos_ausentes(self, parsed: R.Parsed) -> tuple[list[str], bool]:
        """(um texto por artigo citado que não existe na norma citada, se algum artigo citado existe). Só vale para
        norma integral e dividida em artigos: nas outras não dá para afirmar que o artigo não existe."""
        def tem(sql: str, *args: str) -> bool:
            return self.c.con.execute(f"SELECT 1 FROM units WHERE {sql} LIMIT 1", args).fetchone() is not None

        faltam, algum = [], False
        for a, r in self._citadas(parsed)[1]:
            if r.presenca != "integral" or any(tem("unit_id=? OR unit_id LIKE ?", uid, uid + "#%") for uid in _ids_artigo(a, r)):
                algum = True
            elif any(tem("norm_id=? AND unit_id LIKE '%:art.%'", nid) for nid in r.norm_ids):
                faltam.append(f"O art. {a.artigo} de {r.referencia} não foi encontrado no acervo.")
            else:
                algum = True
        return list(dict.fromkeys(faltam)), algum

    def _artigo_ausente(self, parsed: R.Parsed) -> str | None:
        """Motivo de abstenção quando nenhum dos artigos citados existe na norma citada: senão a busca mostraria o artigo
        de mesmo número de outra lei."""
        faltam, algum = self._artigos_ausentes(parsed)
        return faltam[0] if faltam and not algum else None

    def termos_citados(self, q: str, unit_id: str) -> set[str]:
        """Radicais da própria referência (sigla, nome, "art. N") quando o trecho é da norma citada: o texto da lei não
        repete a sigla dela. Se a pergunta cita artigo, o trecho tem de ser um dos artigos citados."""
        u = self.c.unit(unit_id)
        parsed = R.parse(q, self.aliases)
        normas, arts = self._citadas(parsed)
        refs = [n.bruto for n, r in normas if u and u["norm_id"] in r.norm_ids]
        if refs and parsed.artigos:
            do_trecho = [a.bruto for a, r in arts if unit_id.split("#")[0] in _ids_artigo(a, r)]
            refs = refs + do_trecho if do_trecho else []
        return {_n(t)[:5] for ref in refs for t in query_tokens(ref)}

    def termos_sinonimos(self, q: str, texto: str) -> set[str]:
        """Radicais das frases leigas cuja tradução legal aparece no trecho."""
        if self.lexicon is None:
            return set()
        alvo = _stems(texto)
        out: set[str] = set()
        for frase, termos in self.lexicon.matches(q):
            if any(_n(t)[:5] in alvo for termo in termos for t in query_tokens(termo)):
                out |= {_n(t)[:5] for t in query_tokens(frase)}
        return out


def _ids_artigo(a: R.ArtRef, r: Resolucao) -> list[str]:
    return [f"{nid}:art.{a.artigo.replace('-', '')}" for nid in r.norm_ids]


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


def answer(corpus: Corpus, q: str, hits: list[Hit], gate: Gate | None = None, min_cov: float | None = None, top_n: int = 3,
           foco: str = "", similaridade: float | None = None) -> dict:
    chk = gate.check(q, hits) if gate else {"referencias": [], "motivo": None, "avisos": []}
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
        texto_top = cites[0]["trecho"] + " " + cites[0]["norma"]
        cobertos = (gate.termos_citados(q, cites[0]["unit_id"]) |
                    gate.termos_sinonimos(q, texto_top)) if gate else frozenset()
        abstain = coverage(q, texto_top, cobertos) < min_cov
        if similaridade is not None:
            # O cosseno E5 não é uma probabilidade. Para relatos longos,
            # aceite proximidade alta mesmo com pouca sobreposição literal.
            if similaridade >= 0.853 and len(set(query_tokens(q))) >= 4:
                abstain = False
            # Não ignore nomes próprios sem apoio nas fontes recuperadas.
            nomes = re.findall(r"(?<=[a-zà-ÿ] )([A-ZÀ-Þ][a-zà-ÿ]{2,})\b", q)
            evidencia = _n(" ".join(c["trecho"] + " " + c["norma"] for c in cites))
            palavras = set(re.findall(r"\w+", evidencia))
            if similaridade < 0.84 or any(_n(nome) not in palavras for nome in nomes):
                abstain = True
        if abstain and foco:
            # Exige também vocabulário da pergunta original no trecho literal.
            trecho = cites[0]["trecho"]
            comuns = {_n(t)[:5] for t in query_tokens(q) if len(t) >= 4} & _stems(trecho)
            tema_presente = _stems(foco) & _stems(trecho)
            abstain = (not comuns.intersection(tema_presente) or len(tema_presente) < 3
                       or coverage(foco, trecho) < max(min_cov, 0.5))
        if abstain:
            reason = "Os trechos recuperados cobrem pouco da pergunta; não há evidência suficiente no acervo."
    if not cites:
        abstain, reason = True, reason or "Nada recuperado."
    return {"pergunta": q, "abstem": abstain, "motivo_abstencao": reason, "status_referencias": chk["referencias"],
            "avisos": chk["avisos"],
            "citacoes": [] if abstain else cites,
            "aviso": "Resposta extrativa, não é parecer jurídico. Revisão por profissional habilitado necessária."}


def describe_unit(u: dict) -> dict:
    class N:  # adapta para legal.describe sem reabrir a norma
        esfera, nivel = u["esfera"], u["nivel"]
    return describe(N)
