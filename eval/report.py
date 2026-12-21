"""Lê eval/results/raw_*.json e produz summary.json + docs/phase2-evaluation.md (somente números medidos)."""
from __future__ import annotations

import json
import statistics
from collections import defaultdict
from pathlib import Path

from justino.answer import Gate, answer, coverage
from justino.metrics import mrr, ndcg_at_k, percentile, precision_at_k, recall_at_k
from justino.retrieval import Corpus, Hit

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "eval" / "results"
SYSTEMS = ["A", "B_minilm", "B_potion", "C_minilm", "C_potion"]
NOMES = {"A": "A lexical (FTS5/BM25)", "B_minilm": "B semântica MiniLM-multilíngue", "B_potion": "B semântica potion-multilíngue",
         "C_minilm": "C híbrida RRF (A+MiniLM)", "C_potion": "C híbrida RRF (A+potion)"}
KS = (1, 3, 5, 10)


def norm_of(u: str) -> str:
    return u.split(":")[0]


def retr_metrics(rows, qs, level="unit"):
    acc = defaultdict(list)
    for r in rows:
        q = qs[r["id"]]
        if q["comportamento_esperado"] == "abster" or not q["referencias"]:
            continue
        f = (lambda u: u) if level == "unit" else norm_of
        rel = {f(x["unit_id"]) for x in q["referencias"]}
        ranked = []
        for u, _ in r["hits"]:
            if f(u) not in ranked:
                ranked.append(f(u))
        for k in KS:
            acc[f"P@{k}"].append(precision_at_k(ranked, rel, k) if level == "unit" else precision_at_k(ranked, rel, k))
            acc[f"R@{k}"].append(recall_at_k(ranked, rel, k))
            acc[f"nDCG@{k}"].append(ndcg_at_k(ranked, rel, k))
        acc["MRR@10"].append(mrr(ranked, rel, 10))
    return {k: (round(statistics.mean(v), 3) if v else None) for k, v in acc.items()}, len(acc["MRR@10"])


def best_threshold(feats, dev_ids):
    """Escolhe τ no conjunto dev maximizando TPR-FPR (estatística J de Youden)."""
    best = (-9, 0.0)
    for t in [i / 20 for i in range(0, 21)]:
        tp = fp = fn = tn = 0
        for qid, (cov, gate, should) in feats.items():
            if qid not in dev_ids:
                continue
            pred = gate or cov < t
            tp += pred and should; fn += (not pred) and should; fp += pred and (not should); tn += (not pred) and (not should)
        tpr = tp / (tp + fn) if tp + fn else 0
        fpr = fp / (fp + tn) if fp + tn else 0
        if tpr - fpr > best[0] + 1e-9:
            best = (tpr - fpr, t)
    return best[1]


def abst_stats(feats, ids, tau, use_gate=True):
    tp = fp = fn = tn = 0
    for qid in ids:
        cov, gate, should = feats[qid]
        pred = (gate and use_gate) or cov < tau
        tp += pred and should; fn += (not pred) and should; fp += pred and (not should); tn += (not pred) and (not should)
    return {"abstencoes_corretas": tp, "abstencoes_perdidas": fn, "abstencoes_indevidas": fp, "respostas_corretas_mantidas": tn,
            "recall_abstencao": round(tp / (tp + fn), 3) if tp + fn else None,
            "taxa_abstencao_indevida": round(fp / (fp + tn), 3) if fp + tn else None}


def make_report():
    corpus = Corpus(str(ROOT / "data" / "justino.db"))
    gate = Gate(corpus)
    qs = {d["id"]: d for d in (json.loads(x) for x in open(ROOT / "eval/dataset/questions.jsonl", encoding="utf8"))}
    dev = {i for i, d in qs.items() if d["split"] == "dev"}
    test = set(qs) - dev
    raws = {s: json.load(open(RES / f"raw_{s}.json")) for s in SYSTEMS if (RES / f"raw_{s}.json").exists()}
    S: dict = {"sistemas": {}, "n_perguntas": len(qs), "dev": len(dev), "teste": len(test)}
    for s, raw in raws.items():
        rows = raw["rows"]
        rt = [r for r in rows if r["id"] in test]
        entry = {"info": raw["info"]}
        entry["unidade_todas"], entry["n_resp"] = retr_metrics(rows, qs)
        entry["unidade_teste"], entry["n_resp_teste"] = retr_metrics(rt, qs)
        entry["norma_todas"], _ = retr_metrics(rows, qs, "norma")
        lat = [r["ms"] for r in rows]
        entry["latencia_ms"] = {"p50": round(percentile(lat, 50), 1), "p95": round(percentile(lat, 95), 1), "media": round(statistics.mean(lat), 1)}
        cat = defaultdict(list)
        for r in rows:
            cat[qs[r["id"]]["categoria"]].append(r)
        entry["por_categoria_MRR_R@10"] = {c: (lambda m, n: {"n": n, "MRR@10": m.get("MRR@10"), "R@10": m.get("R@10")})(*retr_metrics(v, qs)) for c, v in cat.items() if any(qs[x["id"]]["comportamento_esperado"] != "abster" for x in v)}
        # abstenção e citações
        feats = {}
        by_id = {r["id"]: r for r in rows}
        for qid, r in by_id.items():
            hits = [Hit(u, sc) for u, sc in r["hits"]]
            q = qs[qid]
            u1 = corpus.unit(hits[0].unit_id) if hits else None
            cov = coverage(q["pergunta"], (u1["text"][:700] + " " + u1["norma"]) if u1 else "")
            feats[qid] = (cov, gate.reason(q["pergunta"], hits) is not None, q["comportamento_esperado"] == "abster")
        tau = best_threshold(feats, dev)
        entry["abstencao"] = {
            "tau_escolhido_no_dev": tau,
            "sem_abstencao_teste": abst_stats(feats, test, -1, False),
            "so_cobertura_teste": abst_stats(feats, test, tau, False),
            "cobertura_mais_portao_teste": abst_stats(feats, test, tau, True),
            "cobertura_mais_portao_todas(otimista: dev inclui)": abst_stats(feats, set(qs), tau, True),
        }
        # citações da resposta extrativa (top-3), apenas perguntas com referência esperada e sem abstenção
        cp, ch, warn_need, warn_ok, n_ans, verb_ok, n_cit = [], [], 0, 0, 0, 0, 0
        for qid in test:
            q = qs[qid]
            if q["comportamento_esperado"] == "abster":
                continue
            hits = [Hit(u, sc) for u, sc in by_id[qid]["hits"]]
            a = answer(corpus, q["pergunta"], hits, gate, min_cov=tau)
            rel = {x["unit_id"] for x in q["referencias"]}
            if a["abstem"]:
                continue
            n_ans += 1
            ids = [c["unit_id"] for c in a["citacoes"]]
            cp.append(sum(1 for i in ids if i in rel) / max(1, len(ids)))
            ch.append(1.0 if any(i in rel for i in ids) else 0.0)
            for c in a["citacoes"]:
                n_cit += 1
                full = corpus.unit(c["unit_id"])["text"]
                verb_ok += full.startswith(c["trecho"][:700])
            exp_units = [corpus.unit(x["unit_id"]) for x in q["referencias"]]
            if any(u and u["situacao"] in ("cancelada",) for u in exp_units):
                warn_need += 1
                warn_ok += any(c["avisos"] and c["unit_id"] in rel for c in a["citacoes"])
        entry["citacoes_teste"] = {"respondidas": n_ans, "precisao_citacao@3": round(statistics.mean(cp), 3) if cp else None,
                                   "citacao_correta_em_top3": round(statistics.mean(ch), 3) if ch else None,
                                   "citacoes_literais_do_banco": f"{verb_ok}/{n_cit}", "alerta_de_cancelamento": f"{warn_ok}/{warn_need}"}
        S["sistemas"][s] = entry
    (RES / "summary.json").write_text(json.dumps(S, ensure_ascii=False, indent=1))
    write_md(S)


def write_md(S):
    L = ["# Fase 2: avaliação comparativa de recuperação (gerado por `eval/report.py`)", "",
         f"Perguntas: {S['n_perguntas']} (dev {S['dev']}, teste {S['teste']}). Só entram números medidos nesta execução.", ""]
    names = [s for s in SYSTEMS if s in S["sistemas"]]
    for title, key in (("Todas as perguntas com resposta no acervo (nível de unidade citável)", "unidade_todas"), ("Somente conjunto de teste", "unidade_teste"), ("Nível de norma (acertou a lei/súmula, não necessariamente o artigo)", "norma_todas")):
        L += [f"## {title}", "", "| Sistema | " + " | ".join(["P@1", "P@3", "P@5", "R@1", "R@3", "R@5", "R@10", "MRR@10", "nDCG@3", "nDCG@5", "nDCG@10"]) + " |", "|---|" + "---|" * 11]
        for s in names:
            m = S["sistemas"][s][key]
            L.append(f"| {NOMES[s]} | " + " | ".join(str(m.get(c)) for c in ["P@1", "P@3", "P@5", "R@1", "R@3", "R@5", "R@10", "MRR@10", "nDCG@3", "nDCG@5", "nDCG@10"]) + " |")
        L.append("")
    L += ["## Latência (ms por consulta, após aquecimento) e memória", "", "| Sistema | p50 | p95 | média | RSS pico (MB) | carga (s) |", "|---|---|---|---|---|---|"]
    for s in names:
        e = S["sistemas"][s]
        L.append(f"| {NOMES[s]} | {e['latencia_ms']['p50']} | {e['latencia_ms']['p95']} | {e['latencia_ms']['media']} | {e['info']['rss_pico_mb']} | {e['info']['segundos_carga']} |")
    L += ["", "## Por categoria (MRR@10 / R@10)", ""]
    cats = sorted({c for s in names for c in S["sistemas"][s]["por_categoria_MRR_R@10"]})
    L += ["| Categoria (n) | " + " | ".join(NOMES[s] for s in names) + " |", "|---|" + "---|" * len(names)]
    for c in cats:
        n = S["sistemas"][names[0]]["por_categoria_MRR_R@10"].get(c, {}).get("n")
        L.append(f"| {c} ({n}) | " + " | ".join(f"{S['sistemas'][s]['por_categoria_MRR_R@10'].get(c, {}).get('MRR@10')} / {S['sistemas'][s]['por_categoria_MRR_R@10'].get(c, {}).get('R@10')}" for s in names) + " |")
    L += ["", "## Abstenção (conjunto de teste; τ escolhido no dev)", "", "| Sistema | τ | sem abstenção: perdidas / indevidas | cobertura: recall abst. / indevida | cobertura+portão: recall abst. / indevida |", "|---|---|---|---|---|"]
    for s in names:
        a = S["sistemas"][s]["abstencao"]
        L.append(f"| {NOMES[s]} | {a['tau_escolhido_no_dev']} | {a['sem_abstencao_teste']['abstencoes_perdidas']} / {a['sem_abstencao_teste']['abstencoes_indevidas']} | {a['so_cobertura_teste']['recall_abstencao']} / {a['so_cobertura_teste']['taxa_abstencao_indevida']} | {a['cobertura_mais_portao_teste']['recall_abstencao']} / {a['cobertura_mais_portao_teste']['taxa_abstencao_indevida']} |")
    L += ["", "## Citações da resposta extrativa (teste, top-3)", "", "| Sistema | respondidas | precisão da citação@3 | citação correta em top-3 | citações literais | alerta de cancelamento |", "|---|---|---|---|---|---|"]
    for s in names:
        c = S["sistemas"][s]["citacoes_teste"]
        L.append(f"| {NOMES[s]} | {c['respondidas']} | {c['precisao_citacao@3']} | {c['citacao_correta_em_top3']} | {c['citacoes_literais_do_banco']} | {c['alerta_de_cancelamento']} |")
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "phase2-evaluation-results.md").write_text("\n".join(L) + "\n", encoding="utf8")
    print("\n".join(L))
