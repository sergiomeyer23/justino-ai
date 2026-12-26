"""Baseline da Fase 5 sobre o acervo federal novo (normas.leg.br).

Uso:
  .venv/bin/python scripts/baseline_fase5.py                 # JSON no stdout
  .venv/bin/python scripts/baseline_fase5.py --md docs/phase5-baseline.md

O que mede (só busca lexical FTS5/BM25, o padrão atual; só trechos):
- acervo: normas/unidades/artigos/trechos, hash do acervo e hash lógico do índice;
- perguntas existentes (eval/dataset/questions.jsonl): métricas SOMENTE nas
  perguntas cujas unidades esperadas existem todas neste acervo;
- latência mediana/p95 da busca lexical nas 100 perguntas (5 repetições);
- memória máxima do processo (ru_maxrss) e tamanho do banco;
- abstenção (Gate + answer, min_cov=0.35, o limiar atual) nas perguntas
  marcadas `sem_resposta_no_acervo` e nas elegíveis;
- determinismo: métricas e abstenções calculadas duas vezes devem coincidir.

O que NÃO mede: a baseline completa das 90/100 perguntas exige o banco
original (data/justino.db, acervo do NotebookLM), ausente neste clone.
Números daqui não são comparáveis aos da Fase 2: acervo, perguntas elegíveis
e critério são outros.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import platform
import resource
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts"))

import ingerir_acervo_novo as ing  # noqa: E402
from justino import metrics  # noqa: E402
from justino.answer import Gate, answer  # noqa: E402
from justino.retrieval import Corpus, Lexical  # noqa: E402

MIN_COV = 0.35  # limiar atual de abstenção (api.py/agent.py), não reajustado aqui


def hash_indice(corpus: Corpus) -> str:
    """Hash lógico do índice: unidades e cópia indexável, em ordem estável."""
    h = hashlib.sha256()
    for uid, texto in corpus.con.execute("SELECT unit_id,text FROM units ORDER BY unit_id"):
        h.update(uid.encode("utf8")); h.update(texto.encode("utf8"))
    for cid, idx in corpus.con.execute("SELECT chunk_id,index_text FROM chunks ORDER BY chunk_id"):
        h.update(str(cid).encode()); h.update(idx.encode("utf8"))
    return h.hexdigest()


def medir(corpus: Corpus, perguntas: list[dict]) -> dict:
    lex = Lexical(corpus)
    ids = {r[0] for r in corpus.con.execute("SELECT unit_id FROM units")}
    elegiveis, refs_total, refs_presentes = [], 0, 0
    for q in perguntas:
        refs = [r["unit_id"] for r in q["referencias"]]
        refs_total += len(refs)
        refs_presentes += sum(1 for r in refs if r in ids)
        if refs and all(r in ids for r in refs):
            elegiveis.append(q)

    def metricas(qs: list[dict]) -> dict:
        if not qs:
            return {"n": 0}
        linhas = []
        for q in qs:
            rel = {r["unit_id"] for r in q["referencias"]}
            ranked = [h.unit_id for h in lex.search(q["pergunta"], k=10)]
            linhas.append({
                "id": q["id"], "split": q["split"], "categoria": q["categoria"],
                "esperadas": sorted(rel), "top10": ranked,
                "mrr@10": metrics.mrr(ranked, rel, 10),
                "recall@5": metrics.recall_at_k(ranked, rel, 5),
                "recall@10": metrics.recall_at_k(ranked, rel, 10),
                "ndcg@10": metrics.ndcg_at_k(ranked, rel, 10),
            })
        media = lambda chave: round(sum(l[chave] for l in linhas) / len(linhas), 4)  # noqa: E731
        return {"n": len(qs), "mrr@10": media("mrr@10"), "recall@5": media("recall@5"),
                "recall@10": media("recall@10"), "ndcg@10": media("ndcg@10"), "casos": linhas}

    por_split = {s: metricas([q for q in elegiveis if q["split"] == s])
                 for s in sorted({q["split"] for q in elegiveis})}
    por_categoria = {c: {k: v for k, v in metricas([q for q in elegiveis if q["categoria"] == c]).items() if k != "casos"}
                     for c in sorted({q["categoria"] for q in elegiveis})}

    gate = Gate(corpus)

    def abstencao(qs: list[dict]) -> list[dict]:
        out = []
        for q in qs:
            hits = lex.search(q["pergunta"], k=10)
            r = answer(corpus, q["pergunta"], hits, gate=gate, min_cov=MIN_COV)
            out.append({"id": q["id"], "abstem": r["abstem"],
                        "motivo": r["motivo_abstencao"],
                        "top1": hits[0].unit_id if hits else None})
        return out

    sem_resposta = [q for q in perguntas if q["categoria"] == "sem_resposta_no_acervo"]
    return {
        "perguntas_total": len(perguntas),
        "referencias_total": refs_total,
        "referencias_presentes_neste_acervo": refs_presentes,
        "elegiveis": metricas(elegiveis),
        "por_split": {s: {k: v for k, v in m.items() if k != "casos"} for s, m in por_split.items()},
        "por_categoria": por_categoria,
        "abstencao_sem_resposta_original": abstencao(sem_resposta),
        "abstencao_elegiveis": abstencao(elegiveis),
    }


def latencia(corpus: Corpus, perguntas: list[dict], repeticoes: int = 5) -> dict:
    lex = Lexical(corpus)
    for q in perguntas[:5]:  # aquecimento, fora da medição
        lex.search(q["pergunta"], k=10)
    tempos_ms = []
    for _ in range(repeticoes):
        for q in perguntas:
            t0 = time.perf_counter()
            lex.search(q["pergunta"], k=10)
            tempos_ms.append((time.perf_counter() - t0) * 1000)
    return {"amostra": f"{len(perguntas)} perguntas x {repeticoes} repetições, k=10",
            "mediana_ms": round(metrics.percentile(tempos_ms, 50), 3),
            "p95_ms": round(metrics.percentile(tempos_ms, 95), 3)}


def _br(x) -> str:
    return str(x).replace(".", ",")


def relatorio_md(r: dict) -> str:
    a, m = r["acervo"], r["medicao"]
    e = m["elegiveis"]
    linhas = [
        "# Fase 5 · Baseline (acervo federal novo)",
        "",
        f"Data da medição: {r['data']}. Commit de partida: `{r['commit_partida']}` "
        "(o commit que grava esta baseline é o seguinte). Plano: [`phase5-plan.md`](phase5-plan.md).",
        "",
        "## O que esta baseline é — e o que não é",
        "",
        "O banco original (`data/justino.db`, acervo recuperado do NotebookLM: 245 normas, "
        "10.237 unidades, 16.299 trechos) **não está neste clone**, só na máquina do Sérgio. "
        "Sem ele, a baseline completa das perguntas existentes não roda. Esta baseline mede o "
        "**acervo federal novo** coletado do normas.leg.br em 25/12/2026, ingerido num banco "
        "separado (`data/justino-fase5.db`, não versionado).",
        "",
        "**Estes números não são comparáveis aos da Fase 2** (MRR@10 0,703 lexical): acervo, "
        "perguntas elegíveis e critério são outros. Eles servem de ponto de partida para as "
        "tarefas 5.2–5.4 sobre este acervo, e só.",
        "",
        "## Como reproduzir",
        "",
        "```bash",
        ".venv/bin/python scripts/ingerir_acervo_novo.py \\",
        "    --dir data/supplementary/legislation/federal-normas-leg \\",
        "    --db data/justino-fase5.db",
        ".venv/bin/python scripts/baseline_fase5.py --md docs/phase5-baseline.md",
        "```",
        "",
        "O segundo comando reconstrói o banco, mede duas vezes e regrava este relatório. "
        "Métricas e abstenções devem coincidir entre execuções; latência e memória variam.",
        "",
        "## Acervo novo ingerido",
        "",
        f"- Arquivos: {a['arquivos']} normas federais; hash do acervo (SHA-256 de nome+hash "
        f"de cada arquivo): `{a['hash_acervo']}`",
        f"- Hash lógico do índice (unidades + cópia indexável): `{r['hash_indice']}`",
        f"- Unidades citáveis: {a['unidades']} ({a['artigos']} artigos + {a['cabecalhos']} cabeçalhos); "
        f"trechos indexados (chunks ≤700 caracteres): {a['trechos']}; "
        f"caracteres nas unidades: {a['caracteres_unidades']:,}".replace(",", "."),
        f"- Banco: {a['db_bytes'] / 1e6:.1f} MB. Linhas de metadado do documento-fonte "
        f"descartadas na ingestão: {a['linhas_metadado_removidas']} (não são texto de lei).",
        f"- Normas sem artigo reconhecido: {', '.join(a['normas_sem_artigos']) or 'nenhuma'} "
        "(texto presente só como cabeçalho; segmentação a tratar na tarefa 5.4/OCR).",
        "- Conferência manual (26/12/2026): a coleta contou 13.008 linhas `Art.`; a "
        "segmentação reconheceu 13.007 artigos. A diferença é o `Art. l97` do Código Penal "
        "(letra ele no lugar do 1, no texto-fonte), que caiu dentro do artigo anterior.",
        "- Vigência: **não verificada** para todas as 86 normas. Presença no acervo não prova "
        "vigência; cada norma guarda fonte, arquivo e SHA-256 (tarefa 5.5).",
        "- IDs no padrão do acervo original (`BR-LEI-8078:art.49`), para casar com as "
        "perguntas existentes. O parser antigo perdia o número em `tipo: Lei Ordinária` sem "
        "aspas; o adaptador `scripts/ingerir_acervo_novo.py` lê o frontmatter por chaves e "
        "reusa `segment.units_from_lines` + `ingest.write_db`. Texto oficial intacto.",
        "",
        "## Perguntas existentes neste acervo",
        "",
        f"De {m['perguntas_total']} perguntas em `eval/dataset/questions.jsonl`, "
        f"{m['referencias_presentes_neste_acervo']} de {m['referencias_total']} unidades "
        f"esperadas existem neste acervo. Elegíveis (todas as esperadas presentes): "
        f"**{e['n']} perguntas** — o resto pede norma estadual, municipal, súmula ou norma "
        "federal fora das 86, e só é medível com o banco original.",
        "",
        f"Busca lexical FTS5/BM25 pura (padrão atual), k=10, nas {e['n']} elegíveis: "
        f"**MRR@10 {_br(e['mrr@10'])} · Recall@5 {_br(e['recall@5'])} · Recall@10 {_br(e['recall@10'])} · "
        f"nDCG@10 {_br(e['ndcg@10'])}**.",
        "",
        "| Split | n | MRR@10 | Recall@5 | Recall@10 |",
        "|---|---|---|---|---|",
    ]
    for s, v in m["por_split"].items():
        linhas.append(f"| {s} | {v['n']} | {_br(v['mrr@10'])} | {_br(v['recall@5'])} | {_br(v['recall@10'])} |")
    linhas += ["", "| Categoria | n | MRR@10 | Recall@10 |", "|---|---|---|---|"]
    for c, v in m["por_categoria"].items():
        linhas.append(f"| {c} | {v['n']} | {_br(v['mrr@10'])} | {_br(v['recall@10'])} |")
    falhas = [c for c in e["casos"] if c["recall@10"] < 1]
    linhas += ["", f"Casos elegíveis sem a unidade esperada no top-10: {len(falhas)} de {e['n']}."]
    for c in falhas:
        linhas.append(f"- {c['id']} ({c['categoria']}): esperava {', '.join(c['esperadas'])}; "
                      f"top-3: {', '.join(c['top10'][:3]) or 'nada'}")
    abs_sem = m["abstencao_sem_resposta_original"]
    n_abstem = sum(1 for x in abs_sem if x["abstem"])
    linhas += [
        "",
        "## Abstenção",
        "",
        f"Critério: `Gate` + `answer` com `min_cov={MIN_COV}` (limiar atual, não reajustado), "
        "sobre a busca lexical. Nas perguntas marcadas `sem_resposta_no_acervo` no conjunto "
        f"original ({len(abs_sem)}), o sistema se absteve em **{n_abstem}** e respondeu em "
        f"{len(abs_sem) - n_abstem} — esperado em parte: normas que faltavam no acervo "
        "original (ex.: Lei 14.133, Lei 11.101, Lei 8.429, Código Florestal) entraram no "
        "acervo novo, então parte dessas perguntas deixou de ser 'sem resposta'. Caso a caso:",
        "",
        "| ID | Absteve? | Top-1 | Motivo |",
        "|---|---|---|---|",
    ]
    for x in abs_sem:
        linhas.append(f"| {x['id']} | {'sim' if x['abstem'] else 'não'} | {x['top1'] or '—'} | "
                      f"{(x['motivo'] or '—')[:110]} |")
    q075 = next((x for x in abs_sem if x["id"] == "Q075"), None)
    if q075 and not q075["abstem"]:
        linhas += ["", "**Alerta:** Q075 (alíquota do IPTU em Cascavel, norma municipal ausente) "
                   f"foi respondida com {q075['top1']} em vez de abster — falha real de "
                   "abstenção neste acervo, não explicada pelas normas novas."]
    abs_eleg = m["abstencao_elegiveis"]
    n_falso = sum(1 for x in abs_eleg if x["abstem"])
    linhas += [
        "",
        f"Nas {len(abs_eleg)} elegíveis, abstenção indevida (deveria responder): {n_falso}.",
        "",
        "## Latência e memória",
        "",
        f"- Busca lexical: mediana **{_br(r['latencia']['mediana_ms'])} ms**, p95 "
        f"**{_br(r['latencia']['p95_ms'])} ms** ({r['latencia']['amostra']}, nesta máquina: "
        f"{r['maquina']}).",
        f"- Memória máxima do processo de medição: {_br(r['memoria_max_mb'])} MB (ru_maxrss).",
        "- Latência é sensível à carga da máquina: em três execuções em 26/12/2026 a mediana variou de 13,2 ms a 66,7 ms e o p95 de 110,6 ms a 217,8 ms. Antes de comparar latência entre variantes (tarefa 5.3), repetir em máquina ociosa.",
        "- Busca semântica/híbrida: **não medida** — não há matriz de embeddings para este "
        "acervo neste clone. Gerar vetores é reindexação (tarefa 5.3), não treinamento.",
        "",
        "## Determinismo",
        "",
        f"Métricas e abstenções calculadas duas vezes no mesmo processo: "
        f"{'idênticas' if r['determinismo_ok'] else 'DIFERENTES — investigar'}. "
        "Latência e memória são as únicas grandezas que variam entre execuções.",
        "",
        "## Bloqueios e próximos passos",
        "",
        "- Baseline completa (todas as perguntas, esferas estadual/municipal, súmulas): "
        "exige o banco original ou a pasta `data/raw` da máquina do Sérgio, para juntar e "
        "deduplicar com este acervo sem perder proveniência.",
        "- Tarefa 5.1 (paráfrases + negativos, dev/teste congelado) pode nascer sobre este "
        "acervo federal; categorias estadual/municipal/súmula esperam o banco original.",
        "- Nenhum ajuste de peso, sinônimo ou limiar foi feito nesta rodada (baseline apenas).",
        "",
    ]
    return "\n".join(linhas)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="data/supplementary/legislation/federal-normas-leg")
    ap.add_argument("--db", default="data/justino-fase5.db")
    ap.add_argument("--perguntas", default="eval/dataset/questions.jsonl")
    ap.add_argument("--md", default="")
    a = ap.parse_args()

    acervo = ing.build(a.dir, a.db)
    corpus = Corpus(a.db)
    perguntas = [json.loads(l) for l in open(a.perguntas, encoding="utf8") if l.strip()]
    med1 = medir(corpus, perguntas)
    med2 = medir(corpus, perguntas)
    det = json.dumps(med1, sort_keys=True, ensure_ascii=False) == \
        json.dumps(med2, sort_keys=True, ensure_ascii=False)
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=RAIZ,
                                capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:
        commit = "desconhecido"
    from datetime import date
    r = {
        "data": date.today().isoformat(),
        "commit_partida": commit,
        "maquina": f"{platform.system()} {platform.machine()}, Python {platform.python_version()}",
        "acervo": acervo,
        "hash_indice": hash_indice(corpus),
        "medicao": med1,
        "latencia": latencia(corpus, perguntas),
        "memoria_max_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
        "determinismo_ok": det,
        "categorias_elegiveis": dict(collections.Counter(
            c["categoria"] for c in med1["elegiveis"]["casos"])),
    }
    if a.md:
        Path(a.md).write_text(relatorio_md(r), encoding="utf8")
        print(f"relatório gravado em {a.md}")
    print(json.dumps(r, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
