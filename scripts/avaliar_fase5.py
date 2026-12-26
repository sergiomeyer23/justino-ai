"""Avaliação da tarefa 5.1 da Fase 5: paráfrases e casos negativos.

Uso:
  .venv/bin/python scripts/avaliar_fase5.py                 # JSON no stdout
  .venv/bin/python scripts/avaliar_fase5.py --md docs/phase5-5.1-avaliacao.md

Conjunto: eval/dataset/fase5_parafrases.jsonl (96 itens, dev/teste congelado;
o teste nunca é usado para ajustar peso, limiar ou modelo). Mede a busca
lexical atual (FTS5/BM25, padrão) sobre o acervo federal novo
(data/justino-fase5.db, reconstruível por scripts/ingerir_acervo_novo.py).

Definições:
- Relevância graduada p/ nDCG@10: unidade esperada=2, aceitável=1.
- MRR/Recall contam esperadas+aceitáveis como relevantes.
- Acerto de referência exata: top-1 está nas esperadas (só categoria
  referencia_exata).
- Abstenção: Gate+answer, min_cov=0.35 (limiar atual, não reajustado).
  Precisão = abstenções corretas / abstenções feitas; revocação =
  abstenções corretas / itens que deviam abster.
- Cobertura: fração de itens respondidos (não absteve).
- Erro entre respondidas: respondidas que deviam responder e não têm
  nenhuma unidade esperada/aceitável no top-10, sobre respondidas que
  deviam responder.
- Sobreposição lexical: palavras de conteúdo da pergunta (sem acento,
  sem stopwords, >2 letras) presentes no texto das unidades esperadas,
  divididas pelo total de palavras de conteúdo da pergunta. Mesma régua
  aplicada às perguntas antigas elegíveis para comparar com os 76%
  citados no README (régua original pode diferir; aqui é a mesma p/ os dois).
"""
from __future__ import annotations

import argparse
import collections
import json
import math
import platform
import re
import resource
import subprocess
import sys
import time
import unicodedata
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from justino import metrics  # noqa: E402
from justino.answer import Gate, answer  # noqa: E402
from justino.retrieval import Corpus, Lexical  # noqa: E402

MIN_COV = 0.35
STOP = set("""a o e de do da dos das em no na nos nas por pelo pela pelos pelas para com sem que se
ao aos as um uma uns umas meu minha seu sua ele ela eu voce isso esse essa este esta foi ser sao
tem ter ja mais muito quando onde qual quais como pode posso deve devem sobre entre ate apos
antes depois tambem nao sim ou mas lhe lhes me te nos vos era eram esta estao estava foram
sendo seja sejam tinha tinham vai vao quer quero""".split())


def palavras(texto: str) -> list[str]:
    t = unicodedata.normalize("NFKD", texto.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return [w for w in re.findall(r"[a-z0-9]+", t) if len(w) > 2 and w not in STOP]


def sobreposicao(pergunta: str, textos_esperados: list[str]) -> float | None:
    pq = palavras(pergunta)
    if not pq or not textos_esperados:
        return None
    alvo = set()
    for t in textos_esperados:
        alvo.update(palavras(t))
    return sum(1 for w in pq if w in alvo) / len(pq)


def ndcg_graduado(ranked: list[str], ganhos: dict[str, int], k: int = 10) -> float:
    dcg = sum(ganhos.get(u, 0) / math.log2(i + 1) for i, u in enumerate(ranked[:k], 1))
    ideal = sum(g / math.log2(i + 1)
                for i, g in enumerate(sorted(ganhos.values(), reverse=True)[:k], 1))
    return dcg / ideal if ideal else 0.0


def medir(corpus: Corpus, itens: list[dict], buscador=None, gate: Gate | None = None) -> dict:
    lex = buscador if buscador is not None else Lexical(corpus)
    gate = gate if gate is not None else Gate(corpus)
    textos = dict(corpus.con.execute("SELECT unit_id,text FROM units"))
    casos = []
    for it in itens:
        esp, ace = it["unidades_esperadas"], it["unidades_aceitaveis"]
        rel = set(esp) | set(ace)
        ganhos = {u: 2 for u in esp} | {u: 1 for u in ace}
        hits = lex.search(it["pergunta"], k=10)
        ranked = [h.unit_id for h in hits]
        r = answer(corpus, it["pergunta"], hits, gate=gate, min_cov=MIN_COV)
        casos.append({
            "id": it["id"], "categoria": it["categoria"], "divisao": it["divisao"],
            "deve_abster": it["deve_abster"], "absteve": bool(r["abstem"]),
            "esperadas": esp, "top10": ranked,
            "mrr@10": metrics.mrr(ranked, rel, 10) if rel else None,
            "recall@5": metrics.recall_at_k(ranked, rel, 5) if rel else None,
            "recall@10": metrics.recall_at_k(ranked, rel, 10) if rel else None,
            "ndcg@10": ndcg_graduado(ranked, ganhos) if rel else None,
            "top1_esperada": bool(ranked and ranked[0] in esp),
            "proibida_no_top10": [u for u in it["unidades_proibidas"] if u in ranked],
            "sobreposicao": sobreposicao(it["pergunta"], [textos[u] for u in esp if u in textos]),
        })

    def agrega(cs: list[dict]) -> dict:
        com_rel = [c for c in cs if c["mrr@10"] is not None]
        media = lambda chave, xs: round(sum(x[chave] for x in xs) / len(xs), 4) if xs else None  # noqa: E731
        deviam_abster = [c for c in cs if c["deve_abster"]]
        absteve = [c for c in cs if c["absteve"]]
        absteve_certo = [c for c in cs if c["absteve"] and c["deve_abster"]]
        respondidas_deviam = [c for c in cs if not c["absteve"] and not c["deve_abster"]]
        erro = [c for c in respondidas_deviam if (c["recall@10"] or 0) == 0]
        sob = [c for c in cs if c["sobreposicao"] is not None]
        return {
            "n": len(cs),
            "mrr@10": media("mrr@10", com_rel), "recall@5": media("recall@5", com_rel),
            "recall@10": media("recall@10", com_rel), "ndcg@10": media("ndcg@10", com_rel),
            "sobreposicao_media": media("sobreposicao", sob),
            "abstencao_precisao": round(len(absteve_certo) / len(absteve), 4) if absteve else None,
            "abstencao_revocacao": round(len(absteve_certo) / len(deviam_abster), 4) if deviam_abster else None,
            "cobertura": round(1 - len(absteve) / len(cs), 4) if cs else None,
            "erro_entre_respondidas": round(len(erro) / len(respondidas_deviam), 4) if respondidas_deviam else None,
        }

    ref = [c for c in casos if c["categoria"] == "referencia_exata"]
    return {
        "geral": agrega(casos),
        "por_categoria": {c: agrega([x for x in casos if x["categoria"] == c])
                          for c in sorted({x["categoria"] for x in casos})},
        "por_divisao": {d: agrega([x for x in casos if x["divisao"] == d])
                        for d in sorted({x["divisao"] for x in casos})},
        "acerto_referencia_exata_top1": round(
            sum(c["top1_esperada"] for c in ref) / len(ref), 4) if ref else None,
        "casos": casos,
    }


def sobreposicao_antigas(corpus: Corpus, caminho: str) -> dict:
    textos = dict(corpus.con.execute("SELECT unit_id,text FROM units"))
    vals = []
    for linha in open(caminho, encoding="utf8"):
        if not linha.strip():
            continue
        q = json.loads(linha)
        refs = [r["unit_id"] for r in q.get("referencias", []) if r["unit_id"] in textos]
        if refs and len(refs) == len(q.get("referencias", [])):
            v = sobreposicao(q["pergunta"], [textos[u] for u in refs])
            if v is not None:
                vals.append(v)
    return {"n_elegiveis": len(vals),
            "sobreposicao_media": round(sum(vals) / len(vals), 4) if vals else None}


def latencia(corpus: Corpus, itens: list[dict], repeticoes: int = 5) -> dict:
    lex = Lexical(corpus)
    for it in itens[:5]:
        lex.search(it["pergunta"], k=10)
    tempos = []
    for _ in range(repeticoes):
        for it in itens:
            t0 = time.perf_counter()
            lex.search(it["pergunta"], k=10)
            tempos.append((time.perf_counter() - t0) * 1000)
    return {"amostra": f"{len(itens)} perguntas x {repeticoes} repetições, k=10",
            "mediana_ms": round(metrics.percentile(tempos, 50), 3),
            "p95_ms": round(metrics.percentile(tempos, 95), 3)}


def _br(x) -> str:
    return "—" if x is None else str(x).replace(".", ",")


def relatorio_md(r: dict) -> str:
    m, g = r["medicao"], r["medicao"]["geral"]
    linhas = [
        "# Fase 5 · Tarefa 5.1 — avaliação com paráfrases e casos negativos",
        "",
        f"Data da medição: {r['data']}. Commit de partida: `{r['commit_partida']}`. "
        "Plano: [`phase5-plan.md`](phase5-plan.md). Baseline: [`phase5-baseline.md`](phase5-baseline.md).",
        "",
        "## Conjunto novo",
        "",
        f"`eval/dataset/fase5_parafrases.jsonl`: **{r['total_itens']} itens** sobre o acervo "
        "federal novo (86 normas), separados das 100 perguntas antigas e das 30 de resposta. "
        "Divisão dev/teste congelada e versionada (metade de cada categoria em cada lado); "
        "o teste nunca é usado para ajustar peso, limiar ou modelo. **Revisão jurídica: "
        "pendente** — paráfrases escritas por IA a partir dos temas do mapa de dúvidas, sem "
        "copiar sintagmas do trecho alvo; unidades esperadas verificadas programaticamente "
        "no banco ingerido.",
        "",
        "| Categoria | n | dev | teste | Sobreposição lexical média |",
        "|---|---|---|---|---|",
    ]
    for c, v in m["por_categoria"].items():
        linhas.append(f"| {c} | {v['n']} | {r['contagem'][c]['dev']} | {r['contagem'][c]['teste']} "
                      f"| {_br(v['sobreposicao_media'])} |")
    ant = r["sobreposicao_antigas"]
    comum = m["por_categoria"].get("linguagem_comum", {})
    linhas += [
        "",
        f"Sobreposição lexical (mesma régua nos dois conjuntos): perguntas antigas elegíveis "
        f"neste acervo (n={ant['n_elegiveis']}): **{_br(ant['sobreposicao_media'])}**; categoria "
        f"linguagem_comum nova: **{_br(comum.get('sobreposicao_media'))}**. O README cita 76% "
        "para as antigas com a régua original; aqui a comparação válida é régua contra régua.",
        "",
        "Limitações de categoria neste acervo: esfera confundível e norma ausente testam "
        "abstenção diante de norma municipal/estadual/súmula ausente (não há essas esferas no "
        "acervo novo); OCR ruidoso tem só 4 itens porque o ruído real encontrado é a Lei do "
        "Cheque (só cabeçalho, 26.826 caracteres) e o `Art. l97` do Código Penal dentro do "
        "art. 196. Vigência mede recuperação do dispositivo marcado revogado/redação antiga; "
        "a vigência das 86 normas continua não verificada (tarefa 5.5).",
        "",
        "## Resultado da busca lexical atual (baseline, sem ajuste)",
        "",
        f"Geral (n={g['n']}): **MRR@10 {_br(g['mrr@10'])} · Recall@5 {_br(g['recall@5'])} · "
        f"Recall@10 {_br(g['recall@10'])} · nDCG@10 {_br(g['ndcg@10'])}** (métricas de ranking "
        "só nos itens com unidade esperada). "
        f"Acerto de referência exata (top-1): **{_br(m['acerto_referencia_exata_top1'])}**. "
        f"Abstenção: precisão {_br(g['abstencao_precisao'])}, revocação "
        f"{_br(g['abstencao_revocacao'])}; cobertura {_br(g['cobertura'])}; erro entre "
        f"respondidas {_br(g['erro_entre_respondidas'])}.",
        "",
        "| Categoria | n | MRR@10 | Recall@5 | Recall@10 | nDCG@10 | Prec. abst. | Rev. abst. | Cobertura | Erro resp. |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for c, v in m["por_categoria"].items():
        linhas.append(f"| {c} | {v['n']} | {_br(v['mrr@10'])} | {_br(v['recall@5'])} | "
                      f"{_br(v['recall@10'])} | {_br(v['ndcg@10'])} | {_br(v['abstencao_precisao'])} | "
                      f"{_br(v['abstencao_revocacao'])} | {_br(v['cobertura'])} | "
                      f"{_br(v['erro_entre_respondidas'])} |")
    linhas += ["", "| Divisão | n | MRR@10 | Recall@10 | Cobertura |", "|---|---|---|---|---|"]
    for d, v in m["por_divisao"].items():
        linhas.append(f"| {d} | {v['n']} | {_br(v['mrr@10'])} | {_br(v['recall@10'])} | {_br(v['cobertura'])} |")
    falhas = [c for c in m["casos"] if not c["deve_abster"] and (c["recall@10"] or 0) == 0]
    nao_absteve = [c for c in m["casos"] if c["deve_abster"] and not c["absteve"]]
    absteve_errado = [c for c in m["casos"] if c["absteve"] and not c["deve_abster"]]
    linhas += ["", f"## Onde a busca mais erra", "",
               f"- Sem unidade esperada/aceitável no top-10: **{len(falhas)}** itens que deviam responder.",
               f"- Devia abster e respondeu: **{len(nao_absteve)}** de "
               f"{sum(1 for c in m['casos'] if c['deve_abster'])} casos negativos.",
               f"- Absteve sem dever: **{len(absteve_errado)}** itens.", ""]
    for c in falhas:
        linhas.append(f"- {c['id']} ({c['categoria']}/{c['divisao']}): esperava "
                      f"{', '.join(c['esperadas'])}; top-3: {', '.join(c['top10'][:3]) or 'nada'}")
    if nao_absteve:
        linhas += ["", "Casos negativos respondidos (deviam abster): "
                   + ", ".join(f"{c['id']} ({c['categoria']})" for c in nao_absteve) + "."]
    if absteve_errado:
        linhas += ["", "Abstenções indevidas: "
                   + ", ".join(f"{c['id']} ({c['categoria']})" for c in absteve_errado) + "."]
    linhas += [
        "",
        "## Latência, memória e determinismo",
        "",
        f"- Busca lexical: mediana **{_br(r['latencia']['mediana_ms'])} ms**, p95 "
        f"**{_br(r['latencia']['p95_ms'])} ms** ({r['latencia']['amostra']}, {r['maquina']}).",
        f"- Memória máxima do processo: {_br(r['memoria_max_mb'])} MB (ru_maxrss).",
        f"- Medição repetida duas vezes no mesmo processo: "
        f"{'idêntica' if r['determinismo_ok'] else 'DIFERENTE — investigar'} "
        "(latência/memória variam).",
        "",
        "## Como reproduzir",
        "",
        "```bash",
        ".venv/bin/python scripts/ingerir_acervo_novo.py \\",
        "    --dir data/supplementary/legislation/federal-normas-leg \\",
        "    --db data/justino-fase5.db",
        ".venv/bin/python scripts/avaliar_fase5.py --md docs/phase5-5.1-avaliacao.md",
        "```",
        "",
        "Nenhum ajuste de peso, sinônimo ou limiar foi feito nesta tarefa; ela só cria a "
        "régua e mede a baseline nela. Ajustes das tarefas 5.2–5.4 usam só a divisão dev.",
        "",
    ]
    return "\n".join(linhas)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="data/justino-fase5.db")
    ap.add_argument("--conjunto", default="eval/dataset/fase5_parafrases.jsonl")
    ap.add_argument("--antigas", default="eval/dataset/questions.jsonl")
    ap.add_argument("--md", default="")
    a = ap.parse_args()

    itens = [json.loads(l) for l in open(a.conjunto, encoding="utf8") if l.strip()]
    corpus = Corpus(a.db)
    ids = {r[0] for r in corpus.con.execute("SELECT unit_id FROM units")}
    faltando = sorted({u for it in itens
                       for u in it["unidades_esperadas"] + it["unidades_aceitaveis"]
                       + it["unidades_proibidas"] if u not in ids})
    if faltando:
        raise SystemExit(f"unit_ids inexistentes no banco: {faltando}")
    med1, med2 = medir(corpus, itens), medir(corpus, itens)
    det = json.dumps(med1, sort_keys=True, ensure_ascii=False) == \
        json.dumps(med2, sort_keys=True, ensure_ascii=False)
    contagem: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for it in itens:
        contagem[it["categoria"]][it["divisao"]] += 1
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=RAIZ,
                                capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:
        commit = "desconhecido"
    r = {
        "data": date.today().isoformat(), "commit_partida": commit,
        "maquina": f"{platform.system()} {platform.machine()}, Python {platform.python_version()}",
        "total_itens": len(itens),
        "contagem": {c: dict(v) for c, v in contagem.items()},
        "medicao": med1,
        "sobreposicao_antigas": sobreposicao_antigas(corpus, a.antigas),
        "latencia": latencia(corpus, itens),
        "memoria_max_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
        "determinismo_ok": det,
    }
    if a.md:
        Path(a.md).write_text(relatorio_md(r), encoding="utf8")
        print(f"relatório gravado em {a.md}")
    print(json.dumps(r, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
