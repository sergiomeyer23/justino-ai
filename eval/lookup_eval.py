"""Benchmark ESTRUTURAL de consulta por referência explícita ("art. 12 da Lei 8.078/1990", "Súmula 297 do STJ").

As consultas são geradas AUTOMATICAMENTE a partir do banco (amostra aleatória com semente fixa), sem escolha humana
de trecho. Mede só uma coisa: dado o endereço citável, o sistema devolve a unidade certa? Não mede resposta a
perguntas em linguagem natural (isso é o conjunto independente de perguntas).

  python eval/lookup_eval.py --db data/justino.db --n-art 200 --n-sum 100 --systems A D+A [--out eval/results/lookup.json]

Relevante = a unidade cujo id é exatamente o endereço citado. MRR@10 e hit@1 com IC 95% (bootstrap, semente fixa).
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sqlite3
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).parent))

from justino import refs as R  # noqa: E402
from justino.retrieval import Corpus  # noqa: E402

SEED = 20261221


def sample(db: str, n_art: int, n_sum: int):
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    rnd = random.Random(SEED)
    arts = []
    for uid, nid, label, titulo, numero, data, sit in con.execute(
            "SELECT u.unit_id,u.norm_id,u.label,n.titulo,n.numero,n.data,u.situacao FROM units u JOIN norms n USING(norm_id) "
            "WHERE u.kind='artigo' AND length(u.text)>=80 AND u.situacao='vigente_sem_marca' AND n.esfera IN ('federal','estadual','municipal') "
            "AND u.unit_id NOT LIKE '%#%' ORDER BY u.unit_id"):
        pn = R.parse_normas(titulo or "")
        ref = None
        if pn and pn[0].numero:
            p = pn[0]
            nome = {"lei": "Lei", "lc": "Lei Complementar", "dl": "Decreto-Lei"}.get(p.tipo, "Lei")
            ref = f"{nome} {p.numero}" + (f"/{p.ano}" if p.ano else (f"/{data[:4]}" if data else ""))
        elif "Constituição Federal" in (titulo or ""):
            ref = "Constituição Federal"
        if not ref:
            continue
        m = re.sub(r"(?<=\d)([A-Z])$", r"-\1", label.replace("Art. ", "").strip())   # usuário escreve "10-A"
        arts.append((uid, f"o que diz o art. {m} da {ref}?", "artigo"))
    rnd.shuffle(arts)
    sums = []
    for uid, n in con.execute("SELECT unit_id, norm_id FROM units WHERE norm_id IN ('STJ-SUM','STF-SV') ORDER BY unit_id"):
        num = uid.split(":")[1]
        q = f"Súmula Vinculante {num}" if n == "STF-SV" else f"Súmula {num} do STJ"
        sums.append((uid, q, "sumula"))
    rnd.shuffle(sums)
    return arts[:n_art] + sums[:n_sum]


def boot(xs, rnd, B=10000):
    n = len(xs)
    m = sorted(sum(xs[rnd.randrange(n)] for _ in range(n)) / n for _ in range(B))
    return [round(m[int(0.025 * B)], 3), round(m[int(0.975 * B)], 3)]


def main():
    from run_eval import build_system

    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "justino.db"))
    ap.add_argument("--n-art", type=int, default=200)
    ap.add_argument("--n-sum", type=int, default=100)
    ap.add_argument("--systems", nargs="+", default=["A", "D+A"])
    ap.add_argument("--out")
    a = ap.parse_args()
    qs = sample(a.db, a.n_art, a.n_sum)
    corpus = Corpus(a.db)
    rnd = random.Random(SEED)
    res = {"db": Path(a.db).name, "n_consultas": len(qs), "semente": SEED, "sistemas": {}}
    for s in a.systems:
        sysm = build_system(s, corpus)
        rr: dict[str, list[float]] = {"artigo": [], "sumula": []}
        h1: dict[str, list[float]] = {"artigo": [], "sumula": []}
        for uid, q, tipo in qs:
            ranked = [h.unit_id for h in sysm.search(q, k=10)]
            rr[tipo].append(1 / (ranked.index(uid) + 1) if uid in ranked else 0.0)
            h1[tipo].append(1.0 if ranked[:1] == [uid] else 0.0)
        res["sistemas"][s] = {t: {"n": len(rr[t]), "MRR@10": round(st.mean(rr[t]), 3), "MRR@10_ic95": boot(rr[t], rnd),
                                  "hit@1": round(st.mean(h1[t]), 3), "hit@1_ic95": boot(h1[t], rnd)} for t in rr if rr[t]}
    for s, r in res["sistemas"].items():
        for t, v in r.items():
            print(f"{s:10s} {t:7s} n={v['n']:3d} MRR@10={v['MRR@10']} {v['MRR@10_ic95']}  hit@1={v['hit@1']} {v['hit@1_ic95']}")
    if a.out:
        Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
