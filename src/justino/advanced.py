"""Recuperação avançada (Fase 3): variante D e extras sobre uma base (A, B ou C).

D = referência estrutural + filtros + expansão por léxico:
  1. lê a pergunta com `refs.parse` (norma por número/apelido, súmula, artigo);
  2. busca DIRETA da unidade citada ("art. 7º da Lei 11.340", "Súmula 297") e a coloca em primeiro lugar;
  3. depois vêm os resultados da base, com os trechos DA norma citada antes dos de outras normas que só a mencionam;
  4. filtros opcionais de esfera (federal/estadual/municipal/tribunal) e de data (norma promulgada até X);
  5. expansão opcional da consulta com o léxico de sinônimos (config/sinonimos.json, autoral, não oficial).

Limites conhecidos: o filtro temporal só exclui normas promulgadas DEPOIS da data; não reconstrói versões antigas de um
texto. O filtro de esfera depende do campo `esfera` do acervo. A busca direta só vale se a norma está no acervo
(`presence.NormResolver`); norma só mencionada ou ausente não gera unidade direta.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from . import refs as R
from .presence import NormResolver, sumula_presence
from .retrieval import Corpus, Hit

LEXICON_PATH = Path(__file__).resolve().parents[2] / "config" / "sinonimos.json"
ESFERAS = {"federal", "estadual", "municipal", "tribunal"}


class Lexicon:
    def __init__(self, entries: list[dict]):
        self.rules: list[tuple[re.Pattern, list[str]]] = []
        for e in entries:
            for frase in e["leigo"]:
                pat = re.compile(rf"(?<![\wÀ-ÿ]){re.escape(R.fold(frase))}(?![\wÀ-ÿ])")
                self.rules.append((pat, e["termos"]))

    @classmethod
    def load(cls, path: str | Path | None = None) -> "Lexicon":
        d = json.loads(Path(path or LEXICON_PATH).read_text(encoding="utf8"))
        return cls(d["entradas"])

    def terms(self, q: str) -> list[str]:
        f = R.fold(q)
        out: list[str] = []
        for pat, termos in self.rules:
            if pat.search(f):
                out += [t for t in termos if t not in out]
        return out

    def expand(self, q: str) -> str:
        extra = self.terms(q)
        return q if not extra else f"{q} {' '.join(extra)}"


@dataclass
class Explicacao:
    diretos: list[str] = field(default_factory=list)
    normas_alvo: list[str] = field(default_factory=list)
    consulta_expandida: str | None = None
    filtros: dict = field(default_factory=dict)
    removidos_por_filtro: int = 0


class Directed:
    """Variante D sobre uma base com `.search(q, k)`."""

    def __init__(self, base, corpus: Corpus, aliases: list | None = None, lexicon: Lexicon | None = None, use_lexicon: bool = False,
                 boost: int | None = 0):
        """`boost`: quantas posições sobe um trecho da norma citada (documento principal) frente aos de outras normas.
        None = todos da norma citada antes de todos os demais; 0 (padrão) = não reordena.
        Padrão 0 porque na avaliação histórica (100 perguntas) a reordenação agressiva piorou o MRR de A em vez de melhorar."""
        self.boost = boost
        self.base, self.c = base, corpus
        self.aliases = aliases if aliases is not None else R.load_aliases()
        self.resolver = NormResolver(corpus.con)
        self.lexicon = (lexicon or Lexicon.load()) if use_lexicon else None
        self.name = f"D_directed_{getattr(base, 'name', 'base')}" + ("+lex" if use_lexicon else "") + (f"_b{boost}" if boost is not None else "")
        self.last = Explicacao()
        self._meta: dict[str, tuple[str, str | None, str | None, str]] | None = None

    # -- metadados por unidade (para filtros) --------------------------------------------------
    def meta(self, uid: str) -> tuple[str, str | None, str | None, str] | None:
        if self._meta is None:
            self._meta = {
                u: (n, e, d, s) for u, n, e, d, s in self.c.con.execute(
                    "SELECT u.unit_id,u.norm_id,n.esfera,n.data,u.situacao FROM units u JOIN norms n USING(norm_id)")
            }
        return self._meta.get(uid)

    def _unit_exists(self, uid: str) -> bool:
        return self.meta(uid) is not None

    # -- busca direta --------------------------------------------------------------------------
    def direct(self, q: str) -> tuple[list[str], list[str]]:
        """(unidades citadas explicitamente, normas-alvo disponíveis)."""
        p = R.parse(q, self.aliases)
        diretos: list[str] = []
        alvos: list[str] = []
        for s in p.sumulas:
            r = sumula_presence(self.c.con, s)
            if r.presenca == "integral" and r.norm_ids:
                diretos += [u for u in r.norm_ids if u not in diretos]
        norm_ids_por_ref = {}
        for n in p.normas:
            r = self.resolver.resolve(n)
            if r.presenca in ("integral", "parcial") and r.norm_ids and not r.ambigua:
                norm_ids_por_ref[n.span] = r.norm_ids
                alvos += [x for x in r.norm_ids if x not in alvos]
        unicas = list(norm_ids_por_ref.values())
        for a in p.artigos:
            if a.norma is not None:
                nids = norm_ids_por_ref.get(a.norma.span, [])
            elif len(unicas) == 1:
                nids = unicas[0]        # "art. 7º ... Lei 11.340" sem ligação clara, mas uma única norma na pergunta
            else:
                nids = []               # artigo solto: ambíguo, não escolhe norma
            suf = a.artigo.replace("-", "")
            for nid in nids:
                uid = f"{nid}:art.{suf}"
                if self._unit_exists(uid) and uid not in diretos:
                    diretos.append(uid)
        return diretos, alvos

    # -- filtros -------------------------------------------------------------------------------
    def _passa(self, uid: str, esferas: set[str] | None, ate: str | None, sem_revogados: bool) -> bool:
        m = self.meta(uid)
        if m is None:
            return False
        _nid, esfera, data, sit = m
        if esferas and esfera not in esferas:
            return False
        if ate and data and data > ate:
            return False
        if sem_revogados and sit in ("cancelada", "revogado_marcado"):
            return False
        return True

    # -- busca ---------------------------------------------------------------------------------
    def search(self, q: str, k: int = 10, esferas: list[str] | None = None, promulgada_ate: str | None = None,
               sem_revogados: bool = False) -> list[Hit]:
        ex = Explicacao(filtros={"esferas": esferas, "promulgada_ate": promulgada_ate, "sem_revogados": sem_revogados})
        es = set(esferas) if esferas else None
        if es and not es <= ESFERAS:
            raise ValueError(f"esfera inválida: {es - ESFERAS}")
        diretos, alvos = self.direct(q)
        ex.normas_alvo = alvos
        qq = self.lexicon.expand(q) if self.lexicon else q
        ex.consulta_expandida = qq if qq != q else None
        filtering = bool(es or promulgada_ate or sem_revogados)
        raw = self.base.search(qq, k=max(k * (6 if (filtering or alvos) else 1), k))
        ok_dir = [u for u in diretos if self._passa(u, es, promulgada_ate, sem_revogados)]
        ex.diretos = ok_dir
        ex.removidos_por_filtro = len(diretos) - len(ok_dir)
        rest = []
        for h in raw:
            if h.unit_id in ok_dir:
                continue
            if filtering and not self._passa(h.unit_id, es, promulgada_ate, sem_revogados):
                ex.removidos_por_filtro += 1
                continue
            rest.append(h)
        if alvos:   # documento principal antes de documento que só menciona
            m = self.meta
            if self.boost is None:
                rest = sorted(rest, key=lambda h: 0 if (m(h.unit_id) and m(h.unit_id)[0] in alvos) else 1)
            elif self.boost > 0:
                rest = [h for _, h in sorted(enumerate(rest), key=lambda t: t[0] - (self.boost if (m(t[1].unit_id) and m(t[1].unit_id)[0] in alvos) else 0))]
        out = [Hit(u, 1e3 - i) for i, u in enumerate(ok_dir)] + rest
        self.last = ex
        return out[:k]
