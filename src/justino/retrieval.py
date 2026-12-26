"""Recuperação: A) lexical FTS5/BM25, B) semântica (embeddings), C) híbrida por RRF.

Todos os métodos devolvem listas de unidades citáveis (unit_id) ordenadas, sem repetição:
vários trechos (chunks) da mesma unidade contam uma única vez (vale a posição do melhor).
"""
from __future__ import annotations

import re
import sqlite3
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import numpy as np

STOP = set(
    "a o as os um uma uns umas de do da dos das em no na nos nas por para com sem sobre entre ao aos à às e ou que qual quais "
    "quando como se é são ser foi era há tem têm ter pode podem deve devem qual quem onde mais menos muito já não sim seu sua "
    "seus suas este esta estes estas esse essa esses essas isso isto aquilo lhe lhes me te nos vos meu minha ele ela eles elas "
    "qual existe existem posso pode fazer segundo conforme".split()
)


def _norm(s: str) -> str:
    return unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()


def query_tokens(q: str) -> list[str]:
    toks = re.findall(r"[\wÀ-ÿ]+", q.lower())
    out = [t for t in toks if _norm(t) not in {_norm(s) for s in STOP} and len(t) > 1 or t.isdigit()]
    return out


@dataclass
class Hit:
    unit_id: str
    score: float
    chunk_id: int | None = None


class Corpus:
    """Acesso somente leitura ao SQLite."""

    def __init__(self, db_path: str):
        self.con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        self.chunk_unit: dict[int, str] = {r[0]: r[1] for r in self.con.execute("SELECT chunk_id, unit_id FROM chunks")}
        self.chunk_ids = sorted(self.chunk_unit)

    def unit(self, unit_id: str) -> dict | None:
        r = self.con.execute(
            "SELECT u.unit_id,u.norm_id,u.kind,u.label,u.heading,u.text,u.situacao,u.flags,n.titulo,n.esfera,n.nivel,n.fonte,n.baixado_em "
            "FROM units u JOIN norms n USING(norm_id) WHERE u.unit_id=?", (unit_id,)).fetchone()
        if not r:
            return None
        k = ["unit_id", "norm_id", "kind", "label", "heading", "text", "situacao", "flags", "norma", "esfera", "nivel", "fonte", "baixado_em"]
        return dict(zip(k, r))

    def chunk_texts(self) -> list[tuple[int, str]]:
        return [(r[0], r[1]) for r in self.con.execute("SELECT chunk_id, index_text FROM chunks ORDER BY chunk_id")]


def dedupe_units(pairs: list[tuple[str, float]], k: int) -> list[Hit]:
    seen, out = set(), []
    for uid, sc in pairs:
        if uid in seen:
            continue
        seen.add(uid)
        out.append(Hit(uid, sc))
        if len(out) >= k:
            break
    return out


class Lexical:
    """A) BM25 sobre FTS5 (tokenizer unicode61, sem acentos — a normalização de
    acentos na indexação e na consulta já vem do tokenizer `remove_diacritics 2`).

    Fase 5.2, tudo atrás de flag e desligado por padrão (padrão = baseline):
    - `pesos`: (titulo, ementa, heading, rotulo, corpo) no bm25() do FTS5,
      buscando nessas colunas em vez de só `index_text`. Exige banco ingerido
      com as colunas por campo; em banco antigo, cai para a baseline e marca
      `self.sem_colunas=True`.
    - `radical`: consulta radicalizada contra a cópia `corpo_tratado`.
      Medido isolado no dev, piorou — fica disponível, não recomendado.
    - `lexicon`: expansão por sinônimos controlados (config/sinonimos.json),
      termos acrescentados em OR à consulta. Aceita objeto com `.terms(q)`
      (advanced.Lexicon) para não criar dependência circular.
    """

    name = "A_lexical_bm25"

    def __init__(self, corpus: Corpus, pesos: tuple[float, ...] | None = None,
                 radical: bool = False, lexicon=None):
        self.c = corpus
        self.pesos = pesos
        self.radical = radical
        self.lexicon = lexicon
        cols = {r[1] for r in corpus.con.execute("PRAGMA table_info(chunks_fts)")}
        self.sem_colunas = not {"titulo", "corpo", "corpo_tratado"} <= cols
        if pesos is not None and len(pesos) != 5:
            raise ValueError("pesos deve ser (titulo, ementa, heading, rotulo, corpo)")

    def _match(self, toks: list[str]) -> tuple[str, str]:
        """(expressão MATCH, pesos bm25) conforme as flags."""
        terms = " OR ".join('"' + t.replace('"', "") + '"' for t in toks)
        if self.sem_colunas:
            return terms, ""
        if self.radical:
            return f"corpo_tratado : ({terms})", "0,0,0,0,0,0,1"
        if self.pesos is not None:
            w = ",".join(str(x) for x in self.pesos)
            return f"{{titulo ementa heading rotulo corpo}} : ({terms})", f"0,{w},0"
        return f"index_text : ({terms})", "1,0,0,0,0,0,0"

    def search(self, q: str, k: int = 10, depth: int = 100) -> list[Hit]:
        toks = query_tokens(q)
        if self.lexicon is not None:
            for termo in self.lexicon.terms(q):
                toks += [t for t in query_tokens(termo) if t not in toks]
        if self.radical:
            from .consulta import radical as _radical

            toks = list(dict.fromkeys(_radical(t) for t in toks))
        if not toks:
            return []
        match, pesos = self._match(toks)
        bm = f"bm25(chunks_fts{',' + pesos if pesos else ''})"
        rows = self.c.con.execute(
            f"SELECT c.chunk_id, c.unit_id, {bm} FROM chunks_fts JOIN chunks c ON c.chunk_id = chunks_fts.rowid "
            f"WHERE chunks_fts MATCH ? ORDER BY {bm} LIMIT ?", (match, depth)).fetchall()
        return dedupe_units([(u, -s) for _, u, s in rows], k)


class Dense:
    """B) busca semântica: cosseno em força bruta (numpy). 16 mil vetores não pedem índice aproximado."""

    def __init__(self, corpus: Corpus, emb_path: str, model_name: str, tag: str):
        from .embed import Embedder

        self.c = corpus
        self.name = f"B_dense_{tag}"
        self.mat = np.load(emb_path)  # (n_chunks, d), já normalizado
        self.ids = corpus.chunk_ids
        if self.mat.shape[0] != len(self.ids):
            raise ValueError("matriz de embeddings não bate com os trechos do banco; reconstrua")
        self.emb = Embedder(model_name)

    def search(self, q: str, k: int = 10, depth: int = 100) -> list[Hit]:
        v = self.emb.encode([q])[0]
        sims = self.mat @ v
        top = np.argpartition(-sims, min(depth, len(sims) - 1))[:depth]
        top = top[np.argsort(-sims[top])]
        return dedupe_units([(self.c.chunk_unit[self.ids[i]], float(sims[i])) for i in top], k)


def rrf(lists: list[list[Hit]], k: int = 10, c: int = 60, weights: list[float] | None = None) -> list[Hit]:
    """Reciprocal Rank Fusion: score(d) = sum_i w_i / (c + rank_i(d)). c=60 é o valor usual da literatura."""
    weights = weights or [1.0] * len(lists)
    sc: dict[str, float] = {}
    for w, lst in zip(weights, lists):
        for r, h in enumerate(lst, start=1):
            sc[h.unit_id] = sc.get(h.unit_id, 0.0) + w / (c + r)
    return [Hit(u, s) for u, s in sorted(sc.items(), key=lambda x: -x[1])[:k]]


class Hybrid:
    """C) híbrida: RRF entre A e B."""

    def __init__(self, lexical: Lexical, dense: Dense, c: int = 60, depth: int = 50, weights: list[float] | None = None):
        self.lex, self.den, self.c, self.depth, self.w = lexical, dense, c, depth, weights
        self.name = f"C_hybrid_rrf_{dense.name.split('_', 2)[2]}"

    def search(self, q: str, k: int = 10) -> list[Hit]:
        a = self.lex.search(q, k=self.depth, depth=200)
        b = self.den.search(q, k=self.depth, depth=200)
        return rrf([a, b], k=k, c=self.c, weights=self.w)


# ---- variante D (experimental): referência estrutural explícita ("art. 186 do Código Civil", "súmula 239") ----
RE_SUM = re.compile(r"s[úu]mula(?:\s+vinculante)?\s+(?:n[º°o.]*\s*)?(\d+)", re.I)


def structured_refs(q: str) -> dict:
    sv = bool(re.search(r"s[úu]mula\s+vinculante", q, re.I))
    sums = [int(x) for x in RE_SUM.findall(q)]
    arts = [x.replace(".", "") for x in re.findall(r"\bart(?:igo|s?\.)\s*(\d+(?:\.\d{3})*)", q, re.I)]
    return {"sumulas": sums, "vinculante": sv, "artigos": arts}
