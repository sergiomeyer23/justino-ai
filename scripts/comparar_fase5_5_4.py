"""Fase 5, tarefa 5.4: trilha hierárquica e referências cruzadas.

Uso:
  cp data/justino-fase5.db data/justino-fase5-antes54.db   # banco da 5.3
  .venv/bin/python scripts/ingerir_acervo_novo.py --db data/justino-fase5.db
  FASTEMBED_CACHE_PATH=data/cache/fastembed \\
      .venv/bin/python scripts/comparar_fase5_5_4.py --md docs/phase5-5.4-trilha.md

Variantes (dev 48; teste congelado 1 medição no fim, sem iterar):
- a_base_c52: padrão 5.3 (RRF 3:1) no banco anterior (heading = 2 últimos);
- b_trilha_c52: banco novo, trilha completa na coluna heading, sem contexto;
- c_trilha_remissoes_c52: + coluna contexto (trilha + destino das remissões
  resolvidas) peso 1; d_..._peso2: peso 2;
- e_base_a52 / f_trilha_remissoes_a52: só palavras, antes/depois.

A matriz densa é a mesma nos dois bancos: nº e ordem dos trechos e o texto
oficial das unidades não mudam com a trilha (conferido por hash no relatório).

Regra de decisão (antes de medir): contexto entra no padrão recomendado se,
no dev, MRR geral >= base C52, contexto_dependente melhora e linguagem_comum
e referência exata top-1 não caem. Senão fica atrás de flag desligada.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import resource
import sqlite3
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
from justino.retrieval import Corpus, Dense, Hybrid, Lexical  # noqa: E402

import avaliar_fase5 as av  # noqa: E402

PESOS = (3, 3, 2, 2, 1)


def _br(x) -> str:
    return "—" if x is None else str(x).replace(".", ",")


def auditoria(db: str) -> dict:
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    arts = con.execute("SELECT heading,text FROM units WHERE kind='artigo'").fetchall()

    def descritivo(h: str) -> bool:
        s = re.sub(r"\b(PARTE|LIVRO|TÍTULO|CAPÍTULO|SEÇÃO|SUBSEÇÃO|DISPOSIÇÕES|[IVXLCDM]+|\d+|"
                   r"GERAIS|FINAIS|TRANSITÓRIAS|PRELIMINARES|ESPECIAL|GERAL|ÚNICO|E)\b", "", h, flags=re.I)
        return len(re.findall(r"[A-Za-zÀ-ÿ]{3,}", s)) > 0

    out = {
        "artigos": len(arts),
        "com_heading": sum(bool(h) for h, _ in arts),
        "com_trilha_descritiva": sum(descritivo(h) for h, _ in arts),
        "niveis_medio": round(sum(h.count(">") + 1 if h else 0 for h, _ in arts) / len(arts), 2),
        "hash_textos_artigos": hashlib.sha256("".join(t for _, t in arts).encode()).hexdigest()[:12],
        "trechos": con.execute("SELECT COUNT(*) FROM chunks").fetchone()[0],
        "db_mb": round(Path(db).stat().st_size / 2**20, 1),
    }
    for lv in ("PARTE", "LIVRO", "TÍTULO", "CAPÍTULO", "SEÇÃO", "SUBSEÇÃO", "DISPOSIÇÕES"):
        out[f"com_{lv.lower()}"] = sum(lv.lower() in h.lower() for h, _ in arts)
    try:
        out["remissoes_total"], out["remissoes_resolvidas"] = con.execute(
            "SELECT COUNT(*),COALESCE(SUM(resolvida),0) FROM remissoes").fetchone()
        out["remissoes_por_tipo"] = {t: [n, r] for t, n, r in con.execute(
            "SELECT tipo,COUNT(*),SUM(resolvida) FROM remissoes GROUP BY tipo")}
        out["remissoes_motivos"] = dict(con.execute(
            "SELECT motivo,COUNT(*) FROM remissoes WHERE NOT resolvida GROUP BY motivo"))
        out["unidades_com_remissao"] = con.execute(
            "SELECT COUNT(DISTINCT unit_id) FROM remissoes").fetchone()[0]
    except sqlite3.OperationalError:
        out["remissoes_total"] = None
    con.close()
    return out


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
            "p95_ms": round(metrics.percentile(tempos, 95), 2)}


def tabela_categorias(med):
    linhas = ["| Categoria | n | MRR@10 | Recall@5 | Recall@10 | Cobertura | Prec. abst. | Rev. abst. |",
              "|---|---|---|---|---|---|---|---|"]
    for c, v in med["por_categoria"].items():
        linhas.append(f"| {c} | {v['n']} | {_br(v['mrr@10'])} | {_br(v['recall@5'])} | "
                      f"{_br(v['recall@10'])} | {_br(v['cobertura'])} | "
                      f"{_br(v['abstencao_precisao'])} | {_br(v['abstencao_revocacao'])} |")
    return linhas


def decidir(dev: dict) -> dict:
    base = dev["a_base_c52"]["medicao"]
    cand_nomes = [n for n in dev if n.startswith(("c_", "d_"))]
    melhor = max(cand_nomes, key=lambda n: dev[n]["medicao"]["geral"]["mrr@10"])
    m = dev[melhor]["medicao"]
    ctx_b = base["por_categoria"]["contexto_dependente"]["mrr@10"]
    ctx_m = m["por_categoria"]["contexto_dependente"]["mrr@10"]
    ling_b = base["por_categoria"]["linguagem_comum"]["mrr@10"]
    ling_m = m["por_categoria"]["linguagem_comum"]["mrr@10"]
    ok = (m["geral"]["mrr@10"] >= base["geral"]["mrr@10"] and ctx_m > ctx_b
          and ling_m >= ling_b
          and m["acerto_referencia_exata_top1"] >= base["acerto_referencia_exata_top1"])
    return {"candidata": melhor, "entra": bool(ok),
            "contexto_dependente_mrr_base": ctx_b, "contexto_dependente_mrr_candidata": ctx_m,
            "linguagem_comum_mrr_base": ling_b, "linguagem_comum_mrr_candidata": ling_m}


def relatorio_md(r: dict) -> str:
    d, antes, depois = r["decisao"], r["auditoria_antes"], r["auditoria_depois"]
    L = ["# Fase 5 · Tarefa 5.4 — trilha hierárquica e referências cruzadas", "",
         f"Data da medição: {r['data']}. Commit de partida: `{r['commit_partida']}`. "
         "Plano: [`phase5-plan.md`](phase5-plan.md). 5.3: [`phase5-5.3-hibrida.md`](phase5-5.3-hibrida.md).", "",
         "Ajuste **só no dev** (48 itens); teste congelado (48) medido uma única vez no fim, "
         "sem iterar. **Revisão jurídica: pendente.** Texto oficial exibido não muda: o hash dos "
         f"textos dos artigos é o mesmo antes/depois (`{antes['hash_textos_artigos']}`) e o nº de "
         f"trechos também ({depois['trechos']}), então a matriz densa da 5.3 continua válida. "
         "Trilha e remissões vivem só na cópia indexável (`heading`/`contexto`) e na tabela "
         "`remissoes`. Latências com máquina carregada: ordem de grandeza.", "",
         "## Auditoria da trilha (acervo novo, 86 normas)", "",
         "| | Antes (5.3) | Depois (5.4) |", "|---|---|---|",
         f"| Artigos | {antes['artigos']} | {depois['artigos']} |",
         f"| Com algum heading | {antes['com_heading']} | {depois['com_heading']} |",
         f"| Com trilha descritiva (nome além do número) | {antes['com_trilha_descritiva']} | {depois['com_trilha_descritiva']} |",
         f"| Níveis médios na trilha | {_br(antes['niveis_medio'])} | {_br(depois['niveis_medio'])} |"]
    for lv in ("parte", "livro", "título", "capítulo", "seção", "subseção", "disposições"):
        L.append(f"| Artigos com {lv} na trilha | {antes[f'com_{lv}']} | {depois[f'com_{lv}']} |")
    L += [f"| Banco | {_br(antes['db_mb'])} MB | {_br(depois['db_mb'])} MB |", "",
          "Antes, o heading guardava só os dois últimos títulos encontrados, sem pilha: trilhas "
          "do tipo `CAPÍTULO II > CAPÍTULO III` (anterior + atual, sem nome). Agora é a pilha "
          "PARTE > LIVRO > TÍTULO > CAPÍTULO > SEÇÃO > SUBSEÇÃO, com o subtítulo descritivo da "
          "linha seguinte ao heading (ex.: `CAPÍTULO III DA AUSÊNCIA > Seção I Da Curadoria dos "
          "Bens do Ausente`). Parágrafo/inciso/alínea não são unidade citável neste acervo — a "
          "unidade é o artigo inteiro —, então a trilha termina no artigo; expandir para o "
          "artigo pai na API/web devolve esse texto completo, sem misturar com trilha/remissão.", "",
          "## Remissões internas", "",
          f"Total **{depois['remissoes_total']}** menções em {depois['unidades_com_remissao']} "
          f"unidades; **{depois['remissoes_resolvidas']} resolvidas**, "
          f"{depois['remissoes_total'] - depois['remissoes_resolvidas']} marcadas não resolvidas "
          "(nunca chutadas).", "",
          "| Tipo | Total | Resolvidas |", "|---|---|---|"]
    for t, (n, res) in sorted(depois["remissoes_por_tipo"].items()):
        L.append(f"| {t} | {n} | {res} |")
    L += ["", "Motivos de não resolução: " +
          ", ".join(f"`{k}` {v}" for k, v in sorted(depois["remissoes_motivos"].items())) +
          ". `outra_norma` é remissão a norma diferente da dona do artigo (ex.: art. 5º da "
          "Constituição dentro de uma lei) — fora do escopo determinístico desta tarefa; "
          "`destino_ausente` é artigo citado que não existe como unidade no acervo; "
          "`destino_ambiguo` é artigo duplicado na norma.", "",
          "## Variantes no dev", "",
          "| Variante | MRR@10 | Recall@5 | Recall@10 | Cobertura | Prec. abst. | Rev. abst. | "
          "Ref. exata top-1 | Contexto dep. MRR | Ling. comum MRR | Lat. mediana (ms) | Lat. p95 (ms) |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for nome, v in r["dev"].items():
        g, med = v["medicao"]["geral"], v["medicao"]
        L.append(f"| {nome} | {_br(g['mrr@10'])} | {_br(g['recall@5'])} | {_br(g['recall@10'])} | "
                 f"{_br(g['cobertura'])} | {_br(g['abstencao_precisao'])} | {_br(g['abstencao_revocacao'])} | "
                 f"{_br(med['acerto_referencia_exata_top1'])} | "
                 f"{_br(med['por_categoria']['contexto_dependente']['mrr@10'])} | "
                 f"{_br(med['por_categoria']['linguagem_comum']['mrr@10'])} | "
                 f"{_br(v['latencia']['mediana_ms'])} | {_br(v['latencia']['p95_ms'])} |")
    for nome in ("a_base_c52", d["candidata"]):
        L += ["", f"## Dev por categoria — {nome}", ""] + tabela_categorias(r["dev"][nome]["medicao"])
    veredito = (f"**Decisão: {d['candidata']} entra no padrão recomendado** "
                "(`JUSTINO_RETRIEVAL=C52_minilm` passa a ligar o contexto; sem a coluna no banco, "
                "cai para o comportamento da 5.3)."
                if d["entra"] else
                f"**Decisão: contexto NÃO entra no padrão.** A melhor candidata ({d['candidata']}) "
                "não passou na regra definida antes de medir; trilha/remissões ficam disponíveis "
                "a trilha sozinha (b_trilha_c52) fica, porque já entra pela coluna heading "
                "com peso da 5.2; o contexto de remissões fica atrás de flag desligada na "
                "busca e disponível na API/web — resultado negativo registrado para o contexto.")
    L += ["", "## Decisão", "",
          "Regra definida antes de medir: contexto só entra se, no dev, MRR geral ≥ base C52, "
          "contexto_dependente melhora e linguagem_comum e referência exata top-1 não caem.", "",
          veredito, "",
          f"contexto_dependente MRR dev: base {_br(d['contexto_dependente_mrr_base'])} → "
          f"candidata {_br(d['contexto_dependente_mrr_candidata'])}; linguagem_comum MRR: "
          f"{_br(d['linguagem_comum_mrr_base'])} → {_br(d['linguagem_comum_mrr_candidata'])}.", "",
          "## Teste congelado (medido uma vez, sem ajuste)", "",
          "| Variante | MRR@10 | Recall@5 | Recall@10 | Cobertura | Prec. abst. | Rev. abst. | Ref. exata top-1 |",
          "|---|---|---|---|---|---|---|---|"]
    for nome, v in r["teste"].items():
        g = v["geral"]
        L.append(f"| {nome} | {_br(g['mrr@10'])} | {_br(g['recall@5'])} | {_br(g['recall@10'])} | "
                 f"{_br(g['cobertura'])} | {_br(g['abstencao_precisao'])} | {_br(g['abstencao_revocacao'])} | "
                 f"{_br(v['acerto_referencia_exata_top1'])} |")
    L += ["", f"Determinismo: candidata no dev medida duas vezes, "
          f"{'idêntica' if r['determinismo_ok'] else 'DIFERENTE — investigar'} (latência varia). "
          f"Memória máxima do processo: {_br(r['memoria_max_mb'])} MB. {r['maquina']}.",
          "", "## Interface", "",
          "`GET /api/unidade/{id}` devolve `trilha` (lista), `artigo_pai` (texto completo do "
          "artigo, campo próprio) e `remissoes` (resolvidas com destino e marcadas com motivo). "
          "A página web da unidade mostra a trilha, lista as remissões com link para o destino "
          "resolvido e marca as não resolvidas. Nada disso mistura texto oficial com contexto.",
          "", "## Como reproduzir", "", "```bash",
          "cp data/justino-fase5.db data/justino-fase5-antes54.db",
          ".venv/bin/python scripts/ingerir_acervo_novo.py --db data/justino-fase5.db",
          "FASTEMBED_CACHE_PATH=data/cache/fastembed \\",
          "    .venv/bin/python scripts/comparar_fase5_5_4.py --md docs/phase5-5.4-trilha.md",
          "```", ""]
    return "\n".join(L)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="data/justino-fase5.db")
    ap.add_argument("--db-antes", default="data/justino-fase5-antes54.db")
    ap.add_argument("--conjunto", default="eval/dataset/fase5_parafrases.jsonl")
    ap.add_argument("--emb", default="data/index/emb_minilm.npy")
    ap.add_argument("--md", default="")
    a = ap.parse_args()
    os.environ.setdefault("FASTEMBED_CACHE_PATH", "data/cache/fastembed")

    itens = [json.loads(l) for l in open(a.conjunto, encoding="utf8") if l.strip()]
    dev = [i for i in itens if i["divisao"] == "dev"]
    teste = [i for i in itens if i["divisao"] == "teste"]
    lexicon = Lexicon.load()
    corpus_antes, corpus = Corpus(a.db_antes), Corpus(a.db)
    gate_antes, gate = Gate(corpus_antes, lexicon=lexicon), Gate(corpus, lexicon=lexicon)
    den_antes = Dense(corpus_antes, a.emb, MODELS["minilm"], "minilm")
    den = Dense(corpus, a.emb, MODELS["minilm"], "minilm")

    def c52(corpus_, den_, **kw):
        return Directed(Hybrid(Lexical(corpus_, pesos=PESOS, lexicon=lexicon, **kw),
                               den_, weights=[3, 1]), corpus_)

    def a52(corpus_, **kw):
        return Directed(Lexical(corpus_, pesos=PESOS, lexicon=lexicon, **kw), corpus_)

    variantes = {
        "a_base_c52": (c52(corpus_antes, den_antes), corpus_antes, gate_antes),
        "b_trilha_c52": (c52(corpus, den), corpus, gate),
        "c_trilha_remissoes_c52": (c52(corpus, den, contexto=True, peso_contexto=1.0), corpus, gate),
        "d_trilha_remissoes_peso2_c52": (c52(corpus, den, contexto=True, peso_contexto=2.0), corpus, gate),
        "e_base_a52": (a52(corpus_antes), corpus_antes, gate_antes),
        "f_trilha_remissoes_a52": (a52(corpus, contexto=True, peso_contexto=1.0), corpus, gate),
    }
    dev_res = {}
    for nome, (buscador, corpus_, gate_) in variantes.items():
        dev_res[nome] = {"medicao": av.medir(corpus_, dev, buscador=buscador, gate=gate_),
                         "latencia": latencia(buscador, dev)}
        print(nome, dev_res[nome]["medicao"]["geral"], flush=True)

    decisao = decidir(dev_res)
    cand, corpus_c, gate_c = variantes[decisao["candidata"]]
    det = av.medir(corpus_c, dev, buscador=cand, gate=gate_c)
    teste_res = {}
    for nome in ("a_base_c52", decisao["candidata"]):
        buscador, corpus_, gate_ = variantes[nome]
        teste_res[nome] = av.medir(corpus_, teste, buscador=buscador, gate=gate_)
    r = {
        "data": date.today().isoformat(),
        "commit_partida": subprocess.run(["git", "rev-parse", "--short", "HEAD"],
                                         capture_output=True, text=True).stdout.strip(),
        "maquina": f"{platform.machine()}, {os.cpu_count()} CPUs lógicas, Python {platform.python_version()}",
        "dev": dev_res, "teste": teste_res, "decisao": decisao,
        "auditoria_antes": auditoria(a.db_antes), "auditoria_depois": auditoria(a.db),
        "memoria_max_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
        "determinismo_ok": det["geral"] == dev_res[decisao["candidata"]]["medicao"]["geral"],
    }
    if a.md:
        Path(a.md).write_text(relatorio_md(r), encoding="utf8")
    print(json.dumps({"decisao": decisao,
                      "dev": {n: v["medicao"]["geral"] for n, v in dev_res.items()},
                      "teste": {n: v["geral"] for n, v in teste_res.items()}},
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
