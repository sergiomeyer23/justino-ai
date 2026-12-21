"""IC 95% (bootstrap pareado, 10.000 reamostragens, semente fixa) da diferença de MRR@10 e R@10 contra o sistema A."""
import json
import random
import statistics as st
from pathlib import Path

from justino.metrics import mrr, recall_at_k

ROOT = Path(__file__).resolve().parent.parent
qs = {d["id"]: d for d in (json.loads(x) for x in open(ROOT / "eval/dataset/questions.jsonl", encoding="utf8"))}


def per_q(system):
    raw = json.load(open(ROOT / f"eval/results/raw_{system}.json"))["rows"]
    out = {}
    for r in raw:
        q = qs[r["id"]]
        if q["comportamento_esperado"] == "abster" or not q["referencias"]:
            continue
        rel = {x["unit_id"] for x in q["referencias"]}
        ranked = []
        for u, _ in r["hits"]:
            if u not in ranked:
                ranked.append(u)
        out[r["id"]] = (mrr(ranked, rel, 10), recall_at_k(ranked, rel, 10))
    return out


base = per_q("A")
ids = sorted(base)
rnd = random.Random(20261221)
res = {"n": len(ids), "metodo": "bootstrap pareado por pergunta, 10000 reamostragens, semente 20261221"}
for s in ["B_minilm", "B_potion", "C_minilm", "C_potion"]:
    o = per_q(s)
    for j, name in enumerate(["MRR@10", "R@10"]):
        d = [o[i][j] - base[i][j] for i in ids]
        means = []
        for _ in range(10000):
            samp = [d[rnd.randrange(len(d))] for _ in d]
            means.append(sum(samp) / len(samp))
        means.sort()
        res[f"{s}_menos_A_{name}"] = {"diferenca_media": round(st.mean(d), 3), "ic95": [round(means[250], 3), round(means[9750], 3)]}
(ROOT / "eval/results/bootstrap.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
print(json.dumps(res, ensure_ascii=False, indent=1))
