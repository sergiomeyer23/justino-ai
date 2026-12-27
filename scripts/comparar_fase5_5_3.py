"""Fase 5, tarefa 5.3: RRF e reranqueamento leve, ajuste só no dev.

Uso:
  .venv/bin/python scripts/ingerir_acervo_novo.py --db data/justino-fase5.db
  FASTEMBED_CACHE_PATH=data/cache/fastembed PYTHONPATH=src \\
      .venv/bin/python -m justino.embed minilm data/justino-fase5.db
  FASTEMBED_CACHE_PATH=data/cache/fastembed \\
      .venv/bin/python scripts/comparar_fase5_5_3.py --md docs/phase5-5.3-hibrida.md

Variantes (dev, 48 itens; teste congelado medido uma vez no fim):
- a_combinado_5.2: só palavras (pesos+sinônimos+roteamento), referência;
- b_denso_minilm: só semântica (MiniLM multilíngue, Apache-2.0);
- c_hibrida_atual: Hybrid(Lexical pura, denso) como a API faz hoje (C_minilm);
- d_rrf_w*: Directed(Hybrid(lexical combinada, denso, pesos lexical×denso));
- e_rrf_rerank: Directed(Reranked(melhor RRF do dev, top-30)).

Regra de decisão (definida antes de medir): a candidata de maior MRR@10 no
dev só vira padrão recomendado se MRR geral >= combinado, linguagem_comum
melhora e referência exata top-1 não cai; reranqueador ainda precisa ganhar
>= 0,02 de MRR sobre o melhor RRF sem reranqueio para justificar o custo.
Senão, o padrão continua só palavras (5.2) — resultado negativo é entrega.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import resource
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts"))

from justino import metrics  # noqa: E402
from justino.advanced import Directed, Lexicon  # noqa: E402
from justino.answer import Gate  # noqa: E402
from justino.embed import MODELS  # noqa: E402
from justino.retrieval import Corpus, Dense, Hybrid, Lexical, Reranked  # noqa: E402

import avaliar_fase5 as av  # noqa: E402

PESOS = (3, 3, 2, 2, 1)
PESOS_RRF = [(3, 1), (2, 1), (1, 1), (1, 2)]


def _br(x) -> str:
    return "—" if x is None else str(x).replace(".", ",")


def latencia(buscador, itens, repeticoes=3):
    for it in itens[:3]:
        buscador.search(it["pergunta"], k=10)
    tempos = []
    for _ in range(repeticoes):
        for it in itens:
            t0 = time.perf_counter()
            buscador.search(it["pergunta"], k=10)
            tempos.append((time.perf_counter() - t0) * 1000)
    return {"mediana_ms": round(metrics.percentile(tempos, 50), 2),
            "p95_ms": round(metrics.percentile(tempos, 95), 2),
            "amostra": f"{len(itens)} perguntas x {repeticoes}"}


def rss_mb() -> float:
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)


def tabela_categorias(med):
    linhas = ["| Categoria | n | MRR@10 | Recall@5 | Recall@10 | Cobertura | Prec. abst. | Rev. abst. |",
              "|---|---|---|---|---|---|---|---|"]
    for c, v in med["por_categoria"].items():
        linhas.append(f"| {c} | {v['n']} | {_br(v['mrr@10'])} | {_br(v['recall@5'])} | "
                      f"{_br(v['recall@10'])} | {_br(v['cobertura'])} | "
                      f"{_br(v['abstencao_precisao'])} | {_br(v['abstencao_revocacao'])} |")
    return linhas


def decidir(dev: dict) -> dict:
    base = dev["a_combinado_5.2"]["medicao"]
    cand_nomes = [n for n in dev if n.startswith(("d_rrf", "e_rrf"))]
    melhor = max(cand_nomes, key=lambda n: dev[n]["medicao"]["geral"]["mrr@10"])
    m = dev[melhor]["medicao"]
    comum_b = base["por_categoria"]["linguagem_comum"]["mrr@10"]
    comum_m = m["por_categoria"]["linguagem_comum"]["mrr@10"]
    ok = (m["geral"]["mrr@10"] >= base["geral"]["mrr@10"] and comum_m > comum_b
          and m["acerto_referencia_exata_top1"] >= base["acerto_referencia_exata_top1"])
    if melhor.startswith("e_"):
        melhor_rrf = max((n for n in cand_nomes if n.startswith("d_")),
                         key=lambda n: dev[n]["medicao"]["geral"]["mrr@10"])
        ganho = m["geral"]["mrr@10"] - dev[melhor_rrf]["medicao"]["geral"]["mrr@10"]
        ok = ok and ganho >= 0.02
    else:
        ganho = None
    return {"candidata": melhor, "entra": bool(ok), "ganho_rerank_sobre_rrf": ganho,
            "linguagem_comum_mrr_base": comum_b, "linguagem_comum_mrr_candidata": comum_m}


def relatorio_md(r: dict) -> str:
    d = r["decisao"]
    L = ["# Fase 5 · Tarefa 5.3 — RRF e reranqueamento leve", "",
         f"Data da medição: {r['data']}. Commit de partida: `{r['commit_partida']}`. "
         "Plano: [`phase5-plan.md`](phase5-plan.md). 5.1: [`phase5-5.1-avaliacao.md`](phase5-5.1-avaliacao.md). "
         "5.2: [`phase5-5.2-busca.md`](phase5-5.2-busca.md).", "",
         "Ajuste **só no dev** (48 itens); teste congelado (48) medido uma única vez no fim, "
         "sem iterar. **Revisão jurídica: pendente.** Embeddings: MiniLM multilíngue "
         "(`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, Apache-2.0, o modelo "
         "atual do repo) sobre os trechos do acervo novo — inferência em lote, nenhum treino. "
         f"Reranqueador: `{r['rerank_modelo']}` ({r['rerank_licenca']}, licença compatível com "
         "uso comercial do dono; jina-reranker-v2 é CC-BY-NC e ficou fora). " + (r.get("nota_rerank") or "") + " "
         "Latências com máquina carregada: ordem de grandeza, não ranking fino.", "",
         "## Variantes no dev", "",
         "| Variante | MRR@10 | Recall@5 | Recall@10 | Cobertura | Prec. abst. | Rev. abst. | "
         "Ref. exata top-1 | Ling. comum MRR | Ling. comum R@10 | Lat. mediana (ms) | Lat. p95 (ms) |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for nome, v in r["dev"].items():
        g, med = v["medicao"]["geral"], v["medicao"]
        lc = med["por_categoria"]["linguagem_comum"]
        L.append(f"| {nome} | {_br(g['mrr@10'])} | {_br(g['recall@5'])} | {_br(g['recall@10'])} | "
                 f"{_br(g['cobertura'])} | {_br(g['abstencao_precisao'])} | {_br(g['abstencao_revocacao'])} | "
                 f"{_br(med['acerto_referencia_exata_top1'])} | {_br(lc['mrr@10'])} | {_br(lc['recall@10'])} | "
                 f"{_br(v['latencia']['mediana_ms'])} | {_br(v['latencia']['p95_ms'])} |")
    e = r["embeddings"]
    L += ["", "## Custos medidos", "",
          f"- Re-embed do acervo inteiro: {e['trechos']} trechos, dim {e['dim']}, "
          f"{_br(e['segundos_embedding'])} s de embedding ({_br(e['trechos_por_segundo'])} trechos/s) "
          f"+ {_br(e['segundos_carga_modelo'])} s de carga do modelo (download à parte, uma vez); "
          f"matriz {_br(e['arquivo_mb'])} MB; RSS de pico no build {_br(e['rss_pico_mb'])} MB.",
          f"- Índice: banco {_br(r['db_mb'])} MB + matriz de vetores {_br(r['emb_mb'])} MB; "
          f"cache de modelos em disco {_br(r['cache_modelos_mb'])} MB no total medido (inclui o reranqueador multilíngue descartado e blobs do download; o necessário para o padrão recomendado é só o MiniLM).",
          f"- Memória máxima do processo de medição: {_br(r['memoria_max_mb'])} MB. {r['maquina']}.",
          "- Caminho de volta: sem matriz/modelo, a busca cai para só palavras (combinado 5.2); "
          "reranqueador que falha devolve a ordem da base (`Reranked.falhou`).", ""]
    for nome in ("a_combinado_5.2", d["candidata"]):
        L += [f"## Dev por categoria — {nome}", ""] + tabela_categorias(r["dev"][nome]["medicao"]) + [""]
    veredito = (f"**Decisão: {d['candidata']} vira o padrão recomendado** via `JUSTINO_RETRIEVAL=C52_minilm` "
                "(com queda automática para só palavras 5.2 se matriz/modelo faltarem; o padrão "
                "do código continua `A` até o deploy levar o índice denso junto). Reranqueador "
                "não entra: o leve em inglês derrubou o MRR e o multilíngue custa ~8 s/pergunta "
                "nesta máquina."
                if d["entra"] else
                f"**Decisão: manter só palavras (combinado 5.2) como padrão.** A melhor candidata "
                f"({d['candidata']}) não passou na regra definida antes de medir; híbrida/reranqueio "
                "ficam atrás de flag, sem virar padrão.")
    L += ["## Decisão", "",
          "Regra definida antes de medir: candidata de maior MRR no dev só entra se MRR geral "
          "≥ combinado, linguagem comum melhora, referência exata top-1 não cai; reranqueador "
          "precisa ainda ganhar ≥ 0,02 de MRR sobre o melhor RRF sem reranqueio.", "",
          veredito, "",
          f"Linguagem comum MRR dev: combinado {_br(d['linguagem_comum_mrr_base'])} → "
          f"candidata {_br(d['linguagem_comum_mrr_candidata'])}."
          + (f" Ganho do reranqueador sobre o melhor RRF: {_br(round(d['ganho_rerank_sobre_rrf'], 4))}."
             if d["ganho_rerank_sobre_rrf"] is not None else ""), "",
          "## Teste congelado (medido uma vez, sem ajuste)", "",
          "| Variante | MRR@10 | Recall@5 | Recall@10 | Cobertura | Prec. abst. | Rev. abst. | Ref. exata top-1 |",
          "|---|---|---|---|---|---|---|---|"]
    for nome, v in r["teste"].items():
        g = v["geral"]
        L.append(f"| {nome} | {_br(g['mrr@10'])} | {_br(g['recall@5'])} | {_br(g['recall@10'])} | "
                 f"{_br(g['cobertura'])} | {_br(g['abstencao_precisao'])} | {_br(g['abstencao_revocacao'])} | "
                 f"{_br(v['acerto_referencia_exata_top1'])} |")
    L += ["", f"Determinismo: candidata no dev medida duas vezes, "
          f"{'idêntica' if r['determinismo_ok'] else 'DIFERENTE — investigar'} (latência varia).",
          "", "## Como reproduzir", "", "```bash",
          ".venv/bin/python scripts/ingerir_acervo_novo.py --db data/justino-fase5.db",
          "FASTEMBED_CACHE_PATH=data/cache/fastembed PYTHONPATH=src \\",
          "    .venv/bin/python -m justino.embed minilm data/justino-fase5.db",
          "FASTEMBED_CACHE_PATH=data/cache/fastembed \\",
          "    .venv/bin/python scripts/comparar_fase5_5_3.py --md docs/phase5-5.3-hibrida.md",
          "```", ""]
    return "\n".join(L)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="data/justino-fase5.db")
    ap.add_argument("--conjunto", default="eval/dataset/fase5_parafrases.jsonl")
    ap.add_argument("--emb", default="data/index/emb_minilm.npy")
    ap.add_argument("--rerank", default="bge-v2-m3-int8")
    ap.add_argument("--md", default="")
    ap.add_argument("--sem-rerank", action="store_true")
    ap.add_argument("--nota-rerank", default="")
    a = ap.parse_args()
    os.environ.setdefault("FASTEMBED_CACHE_PATH", "data/cache/fastembed")

    itens = [json.loads(l) for l in open(a.conjunto, encoding="utf8") if l.strip()]
    dev = [i for i in itens if i["divisao"] == "dev"]
    teste = [i for i in itens if i["divisao"] == "teste"]
    corpus = Corpus(a.db)
    lexicon = Lexicon.load()
    gate = Gate(corpus, lexicon=lexicon)
    lex_comb = Lexical(corpus, pesos=PESOS, lexicon=lexicon)
    den = Dense(corpus, a.emb, MODELS["minilm"], "minilm")

    variantes = {
        "a_combinado_5.2": Directed(lex_comb, corpus),
        "b_denso_minilm": den,
        "c_hibrida_atual": Hybrid(Lexical(corpus), den),
    }
    for wl, wd in PESOS_RRF:
        variantes[f"d_rrf_lex{wl}_den{wd}"] = Directed(
            Hybrid(lex_comb, den, weights=[wl, wd]), corpus)

    dev_res = {}
    for nome, buscador in variantes.items():
        dev_res[nome] = {"medicao": av.medir(corpus, dev, buscador=buscador, gate=gate),
                         "latencia": latencia(buscador, dev)}
        print(nome, dev_res[nome]["medicao"]["geral"], flush=True)

    if not a.sem_rerank:
        melhor_rrf = max((n for n in variantes if n.startswith("d_")),
                         key=lambda n: dev_res[n]["medicao"]["geral"]["mrr@10"])
        wl, wd = (int(x) for x in melhor_rrf.removeprefix("d_rrf_lex").split("_den"))
        reranked = Directed(Reranked(Hybrid(lex_comb, den, weights=[wl, wd]), corpus,
                                     model=a.rerank, depth=30), corpus)
        variantes["e_rrf_rerank"] = reranked
        dev_res["e_rrf_rerank"] = {"medicao": av.medir(corpus, dev, buscador=reranked, gate=gate),
                                   "latencia": latencia(reranked, dev, repeticoes=1)}  # cross-encoder: 1 repetição basta p/ ordem de grandeza
        print("e_rrf_rerank", dev_res["e_rrf_rerank"]["medicao"]["geral"],
              "falhou=", reranked.base.falhou, flush=True)

    decisao = decidir(dev_res)
    cand = variantes[decisao["candidata"]]
    amostra_det = dev[:12] if decisao["candidata"].startswith("e_") else dev
    det = av.medir(corpus, amostra_det, buscador=cand, gate=gate)
    det_ref = av.medir(corpus, amostra_det, buscador=cand, gate=gate) if amostra_det is not dev else None
    teste_res = {nome: av.medir(corpus, teste, buscador=variantes[nome], gate=gate)
                 for nome in ("a_combinado_5.2", decisao["candidata"])}
    emb_info = json.loads(Path(a.emb).with_suffix(".json").read_text(encoding="utf8"))
    cache = Path(os.environ["FASTEMBED_CACHE_PATH"])
    cache_mb = round(sum(p.stat().st_size for p in cache.rglob("*") if p.is_file()) / 2**20, 1) \
        if cache.exists() else None
    from justino.retrieval import RERANK_MODELS
    r = {
        "data": date.today().isoformat(),
        "commit_partida": subprocess.run(["git", "rev-parse", "--short", "HEAD"],
                                         capture_output=True, text=True).stdout.strip(),
        "maquina": f"{platform.machine()}, {os.cpu_count()} CPUs lógicas, Python {platform.python_version()}",
        "dev": dev_res, "teste": teste_res, "decisao": decisao,
        "embeddings": emb_info,
        "db_mb": round(Path(a.db).stat().st_size / 2**20, 1),
        "emb_mb": round(Path(a.emb).stat().st_size / 2**20, 1),
        "cache_modelos_mb": cache_mb, "memoria_max_mb": rss_mb(),
        "rerank_modelo": RERANK_MODELS[a.rerank][0], "rerank_licenca": RERANK_MODELS[a.rerank][1],
        "nota_rerank": a.nota_rerank,
        "determinismo_ok": det["geral"] == (det_ref or dev_res[decisao["candidata"]]["medicao"])["geral"],
    }
    if a.md:
        Path(a.md).write_text(relatorio_md(r), encoding="utf8")
    print(json.dumps({"decisao": decisao,
                      "dev": {n: v["medicao"]["geral"] for n, v in dev_res.items()},
                      "teste": {n: v["geral"] for n, v in teste_res.items()}},
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
