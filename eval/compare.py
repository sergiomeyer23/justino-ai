"""Compara sistemas de recuperação em um conjunto de perguntas, com IC 95% (bootstrap) e diferença pareada contra a base.

  python eval/compare.py --questions eval/dataset/questions.jsonl --prefix raw_ --systems A C_minilm D-A DL-A ... \
        [--baseline A] [--split dev|test|all] [--out eval/results/compare_x.json]

Só perguntas com resposta esperada e referência (as de abstenção têm outra métrica). Relevância: unidade citável marcada
no conjunto. Nada aqui é ajustado em dados de teste: o limiar/pesos dos sistemas são fixos e anteriores à medição.
"""
from __future__ import annotations

import argparse
import json
import random
import statistics as st
from pathlib import Path

from justino.metrics import mrr, ndcg_at_k, recall_at_k

ROOT = Path(__file__).resolve().parent.parent
SEED = 20261221
B = 10000


def load_q(path: str, split: str):
    qs = [json.loads(x) for x in open(path, encoding="utf8")]
    out = {}
    for q in qs:
        if q.get("comportamento_esperado") == "abster" or not q.get("referencias"):
            continue
        if split != "all" and q.get("split") != split:
            continue
        out[q["id"]] = q
    return out


def per_question(raw_path: Path, qs: dict) -> dict[str, tuple[float, float, float]]:
    out = {}
    for r in json.load(open(raw_path))["rows"]:
        q = qs.get(r["id"])
        if not q:
            continue
        rel = {x["unit_id"] for x in q["referencias"]}
        ranked: list[str] = []
        for u, _ in r["hits"]:
            if u not in ranked:
                ranked.append(u)
        out[r["id"]] = (mrr(ranked, rel, 10), recall_at_k(ranked, rel, 10), ndcg_at_k(ranked, rel, 10))
    return out


def ci(xs: list[float], rnd: random.Random) -> list[float]:
    n = len(xs)
    m = sorted(sum(xs[rnd.randrange(n)] for _ in range(n)) / n for _ in range(B))
    return [round(m[int(0.025 * B)], 3), round(m[int(0.975 * B)], 3)]


def compare(questions: str, systems: list[str], baseline: str, split: str, prefix: str = "raw_", resdir: Path | None = None) -> dict:
    resdir = resdir or ROOT / "eval" / "results"
    qs = load_q(questions, split)
    data = {s: per_question(resdir / f"{prefix}{s}.json", qs) for s in systems}
    ids = sorted(set.intersection(*[set(v) for v in data.values()]))
    rnd = random.Random(SEED)
    res = {"perguntas_avaliadas": len(ids), "split": split, "baseline": baseline, "bootstrap": f"pareado por pergunta, {B} reamostragens, semente {SEED}",
           "sistemas": {}}
    for s in systems:
        row = {}
        for j, name in enumerate(["MRR@10", "R@10", "nDCG@10"]):
            xs = [data[s][i][j] for i in ids]
            row[name] = {"media": round(st.mean(xs), 3), "ic95": ci(xs, rnd)}
            if s != baseline:
                d = [data[s][i][j] - data[baseline][i][j] for i in ids]
                row[f"{name}_menos_{baseline}"] = {"media": round(st.mean(d), 3), "ic95": ci(d, rnd),
                                                  "melhora_em": sum(1 for x in d if x > 1e-9), "piora_em": sum(1 for x in d if x < -1e-9)}
        res["sistemas"][s] = row
    # por categoria (n pequeno: só descritivo, sem IC)
    cats: dict[str, dict[str, list[float]]] = {}
    for i in ids:
        c = qs[i].get("categoria", "?")
        for s in systems:
            cats.setdefault(c, {}).setdefault(s, []).append(data[s][i][0])
    res["mrr_por_categoria"] = {c: {"n": len(next(iter(v.values()))), **{s: round(st.mean(x), 3) for s, x in v.items()}} for c, v in cats.items()}
    return res


def to_markdown(res: dict) -> str:
    L = [f"Perguntas avaliadas: {res['perguntas_avaliadas']} (split: {res['split']}). IC 95% por bootstrap pareado; baseline: {res['baseline']}.", "",
         "| Sistema | MRR@10 [IC95] | R@10 [IC95] | ΔMRR vs base [IC95] (melhora/piora) |", "|---|---|---|---|"]
    for s, r in res["sistemas"].items():
        d = r.get(f"MRR@10_menos_{res['baseline']}")
        dd = f"{d['media']:+.3f} {d['ic95']} ({d['melhora_em']}/{d['piora_em']})" if d else "baseline"
        L.append(f"| {s} | {r['MRR@10']['media']} {r['MRR@10']['ic95']} | {r['R@10']['media']} {r['R@10']['ic95']} | {dd} |")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--questions", default=str(ROOT / "eval/dataset/questions.jsonl"))
    ap.add_argument("--systems", nargs="+", required=True)
    ap.add_argument("--baseline", default="A")
    ap.add_argument("--split", default="all", choices=["all", "dev", "test"])
    ap.add_argument("--prefix", default="raw_")
    ap.add_argument("--out")
    a = ap.parse_args()
    res = compare(a.questions, a.systems, a.baseline, a.split, a.prefix)
    if a.out:
        Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print(to_markdown(res))


if __name__ == "__main__":
    main()
