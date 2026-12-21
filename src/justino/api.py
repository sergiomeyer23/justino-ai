"""Protótipo de API local (somente leitura). Padrão: busca lexical A. Híbrida opcional: JUSTINO_RETRIEVAL=C_minilm.

Execução local:  JUSTINO_DB=data/justino.db uvicorn justino.api:app --host 127.0.0.1 --port 8000
Sem autenticação: NÃO expor na internet. Respostas são extrativas (trechos literais) e não são parecer jurídico.
"""
from __future__ import annotations

import os
from functools import lru_cache

from fastapi import FastAPI, HTTPException, Query

from .answer import Gate, answer
from .retrieval import Corpus, Lexical

app = FastAPI(title="JUSTINO (protótipo local)", version="0.2.0")
MIN_COV = float(os.environ.get("JUSTINO_MIN_COVERAGE", "0.35"))  # limiar escolhido no conjunto dev (ver docs/phase2-report.md)


@lru_cache(maxsize=1)
def _state():
    db = os.environ.get("JUSTINO_DB", "data/justino.db")
    if not os.path.exists(db):
        raise HTTPException(503, "banco não encontrado; rode a ingestão (python -m justino.ingest)")
    corpus = Corpus(db)
    mode = os.environ.get("JUSTINO_RETRIEVAL", "A")
    if mode == "A":
        sysm = Lexical(corpus)
    else:  # ex.: C_minilm, B_minilm; exige data/index/emb_*.npy
        from .embed import MODELS
        from .retrieval import Dense, Hybrid

        kind, tag = mode.split("_")
        den = Dense(corpus, os.path.join(os.environ.get("JUSTINO_INDEX", "data/index"), f"emb_{tag}.npy"), MODELS[tag], tag)
        sysm = den if kind == "B" else Hybrid(Lexical(corpus), den)
    return corpus, sysm, Gate(corpus)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/search")
def search(q: str = Query(min_length=2, max_length=500), k: int = Query(5, ge=1, le=20)):
    corpus, sysm, _ = _state()
    out = []
    for h in sysm.search(q, k=k):
        u = corpus.unit(h.unit_id)
        if u:
            out.append({"unit_id": u["unit_id"], "norma": u["norma"], "rotulo": u["label"], "score": h.score, "situacao": u["situacao"], "trecho": u["text"][:500]})
    return {"consulta": q, "resultados": out}


@app.get("/answer")
def get_answer(q: str = Query(min_length=2, max_length=500)):
    corpus, sysm, gate = _state()
    return answer(corpus, q, sysm.search(q, k=10), gate, min_cov=MIN_COV)
