"""Fase 5, tarefa 5.2: compara cada mudança isolada contra a baseline, só no dev.

Uso:
  .venv/bin/python scripts/ingerir_acervo_novo.py --db data/justino-fase5.db
  .venv/bin/python scripts/comparar_fase5_5_2.py --md docs/phase5-5.2-busca.md

Regras (plano): ajuste só na divisão dev; o teste congelado é medido uma
única vez no fim (baseline × combinado), sem iterar sobre ele. Cada variante
é uma mudança por vez sobre a baseline lexical da 5.1:

- pesos: BM25 por campo (titulo, ementa, heading, rotulo, corpo);
- acentos: já normalizados pelo tokenizer FTS5 — verifica-se que tirar os
  acentos da pergunta não muda o ranking no dev;
- radical: consulta radicalizada contra a cópia tratada;
- sinonimos: expansão OR do léxico controlado (config/sinonimos.json);
- sinonimos+gate: idem + Gate contando a frase leiga como coberta quando o
  termo legal aparece no trecho;
- roteamento: Directed (refs.parse + busca direta) sobre a lexical;
- combinado: roteamento + pesos + sinônimos + gate com léxico.
"""
from __future__ import annotations

import argparse
import json
import platform
import resource
import subprocess
import sys
import time
import unicodedata
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts"))

from justino import metrics  # noqa: E402
from justino.advanced import Directed, Lexicon  # noqa: E402
from justino.answer import Gate  # noqa: E402
from justino.retrieval import Corpus, Lexical  # noqa: E402

import avaliar_fase5 as av  # noqa: E402

PESOS = (3, 3, 2, 2, 1)  # titulo, ementa, heading, rotulo, corpo (escolhido no dev)


def variantes(corpus: Corpus, lexicon: Lexicon) -> dict[str, tuple]:
    gate, gate_lex = Gate(corpus), Gate(corpus, lexicon=lexicon)
    return {
        "baseline": (Lexical(corpus), gate),
        "pesos (1,1,1,1,1)": (Lexical(corpus, pesos=(1, 1, 1, 1, 1)), gate),
        "pesos (3,3,2,2,1)": (Lexical(corpus, pesos=PESOS), gate),
        "pesos (10,5,2,5,1)": (Lexical(corpus, pesos=(10, 5, 2, 5, 1)), gate),
        "radical": (Lexical(corpus, radical=True), gate),
        "sinonimos": (Lexical(corpus, lexicon=lexicon), gate),
        "sinonimos+gate": (Lexical(corpus, lexicon=lexicon), gate_lex),
        "roteamento": (Directed(Lexical(corpus), corpus), gate),
        "combinado": (Directed(Lexical(corpus, pesos=PESOS, lexicon=lexicon), corpus), gate_lex),
    }


def latencia(buscador, itens: list[dict], repeticoes: int = 5) -> dict:
    for it in itens[:5]:
        buscador.search(it["pergunta"], k=10)
    tempos = []
    for _ in range(repeticoes):
        for it in itens:
            t0 = time.perf_counter()
            buscador.search(it["pergunta"], k=10)
            tempos.append((time.perf_counter() - t0) * 1000)
    return {"mediana_ms": round(metrics.percentile(tempos, 50), 3),
            "p95_ms": round(metrics.percentile(tempos, 95), 3)}


def sem_acento(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def _br(x) -> str:
    return "—" if x is None else str(x).replace(".", ",")


def tabela_categorias(med: dict) -> list[str]:
    linhas = ["| Categoria | n | MRR@10 | Recall@5 | Recall@10 | Cobertura | Prec. abst. | Rev. abst. |",
              "|---|---|---|---|---|---|---|---|"]
    for c, v in med["por_categoria"].items():
        linhas.append(f"| {c} | {v['n']} | {_br(v['mrr@10'])} | {_br(v['recall@5'])} | "
                      f"{_br(v['recall@10'])} | {_br(v['cobertura'])} | "
                      f"{_br(v['abstencao_precisao'])} | {_br(v['abstencao_revocacao'])} |")
    return linhas


def relatorio_md(r: dict) -> str:
    L = ["# Fase 5 · Tarefa 5.2 — FTS5 com pesos por campo e consulta tratada", "",
         f"Data da medição: {r['data']}. Commit de partida: `{r['commit_partida']}`. "
         "Plano: [`phase5-plan.md`](phase5-plan.md). Baseline: [`phase5-baseline.md`](phase5-baseline.md). "
         "Avaliação: [`phase5-5.1-avaliacao.md`](phase5-5.1-avaliacao.md).", "",
         "Cada mudança foi comparada **isolada** contra a baseline lexical da 5.1, "
         "**só na divisão dev** (48 itens) do conjunto de paráfrases. O teste congelado "
         "(48 itens) foi medido uma única vez no fim, sem iterar sobre ele. "
         "**Revisão jurídica: pendente** (sinônimos autorais, sem validação de jurista). "
         "Tudo atrás de flag, desligado por padrão: `Lexical(pesos=..., radical=..., "
         "lexicon=...)`, `Gate(lexicon=...)` e o roteamento `Directed` já existente. "
         "O texto oficial exibido não muda (teste byte a byte em "
         "`tests/test_fase5_5_2_busca.py`); tratamento só na cópia indexável. "
         "A baseline aqui é remedida no banco novo (colunas por campo mudam a "
         "estatística de comprimento do BM25): MRR@10 dev 0,2821 contra 0,2929 "
         "na 5.1 — a comparação válida é variante contra baseline no mesmo banco. "
         "Latências foram medidas com a máquina carregada e variam entre variantes "
         "de busca idêntica; servem como ordem de grandeza, não como ranking fino.", "",
         "## Variantes isoladas no dev", "",
         "| Variante | MRR@10 | Recall@5 | Recall@10 | Cobertura | Prec. abst. | Rev. abst. | "
         "Ref. exata top-1 | Lat. mediana (ms) | Lat. p95 (ms) |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for nome, v in r["dev"].items():
        g = v["medicao"]["geral"]
        L.append(f"| {nome} | {_br(g['mrr@10'])} | {_br(g['recall@5'])} | {_br(g['recall@10'])} | "
                 f"{_br(g['cobertura'])} | {_br(g['abstencao_precisao'])} | {_br(g['abstencao_revocacao'])} | "
                 f"{_br(v['medicao']['acerto_referencia_exata_top1'])} | "
                 f"{_br(v['latencia']['mediana_ms'])} | {_br(v['latencia']['p95_ms'])} |")
    L += ["", "Latência: 48 perguntas dev × 5 repetições, k=10, "
          f"{r['maquina']}. Memória máxima do processo de medição: {_br(r['memoria_max_mb'])} MB. "
          f"Banco reingerido com colunas por campo: {_br(r['db_mb'])} MB "
          "(era 44,7 MB só com `index_text`; o custo é a cópia por campo + tratada).", "",
          f"Acentos: tirar os acentos das 48 perguntas dev **quase não muda o ranking** "
          f"({r['acentos_iguais']}/48 idênticos; a diferença restante é stopword "
          "acentuada na tokenização da consulta) — o tokenizer FTS5 "
          "`unicode61 remove_diacritics 2` já normalizava indexação e consulta. "
          "Nenhuma mudança necessária; registrado como verificado, não como ganho.", ""]
    for nome in ("baseline", "combinado"):
        L += [f"## Dev por categoria — {nome}", ""] + tabela_categorias(r["dev"][nome]["medicao"]) + [""]
    L += ["## O que entrou, o que foi descartado", "",
          "- **Pesos por campo (3,3,2,2,1): entrou (flag).** Melhora o geral e a referência "
          "exata no dev; pesos maiores (10,5,2,5,1) ganham pouco e derrubam mais o sinônimo "
          "jurídico, por isso o moderado. Ementa está vazia neste acervo e heading é fraco "
          "(só “TÍTULO I” etc.) — o ganho vem de título/rótulo; com ementa de verdade, "
          "remedir.",
          "- **Acentos: já estava feito** pelo tokenizer; verificado, sem mudança.",
          "- **Radicalização leve: descartada como padrão.** Isolada, piorou o geral e a "
          "referência exata no dev (ajudou só contexto_dependente). A cópia tratada continua "
          "gravada no índice (`corpo_tratado`) e a flag existe, para a 5.3 poder testar sem "
          "reingerir — mas não entra no combinado.",
          "- **Sinônimos controlados: entrou (flag), maior ganho isolado.** Léxico v2 em "
          "`config/sinonimos.json` (54 entradas, justificativa por entrada, "
          "`pares_proibidos` validados na carga). O par perigoso que já estava no arquivo "
          "(prescrição expandindo para decadência) foi removido. Sem o Gate com léxico, a "
          "busca acha o trecho e o sistema abstém por vocabulário: por isso "
          "`sinonimos+gate` é a forma que entra.",
          "- **Roteamento de referência exata: entrou.** `Directed` (refs.parse + busca "
          "direta) já existia e a API já o usava; a baseline da 5.1 media só a lexical. "
          "No dev ele leva a referência exata a top-1 perfeito — inclusive o caso "
          "“artigo 121 do Código Penal”, que a lexical entregava para outras leis. "
          "Linguagem comum continua na lexical preparada para a híbrida da 5.3; pergunta "
          "ambígua/sem evidência continua abstendo pelo Gate (min_cov=0,35, não reajustado).",
          "- **Combinado** = roteamento + pesos + sinônimos + gate com léxico, atrás das "
          "mesmas flags. Não vira padrão do produto nesta tarefa: quem liga é a 5.3, "
          "comparando com a híbrida.", "",
          "## Teste congelado (medido uma vez, sem ajuste)", "",
          "| Variante | MRR@10 | Recall@5 | Recall@10 | Cobertura | Prec. abst. | Rev. abst. | Ref. exata top-1 |",
          "|---|---|---|---|---|---|---|---|"]
    for nome, v in r["teste"].items():
        g = v["geral"]
        L.append(f"| {nome} | {_br(g['mrr@10'])} | {_br(g['recall@5'])} | {_br(g['recall@10'])} | "
                 f"{_br(g['cobertura'])} | {_br(g['abstencao_precisao'])} | {_br(g['abstencao_revocacao'])} | "
                 f"{_br(v['acerto_referencia_exata_top1'])} |")
    L += [""] + tabela_categorias(r["teste"]["combinado"]) + [
        "", f"Determinismo: combinado no dev medido duas vezes, "
        f"{'idêntico' if r['determinismo_ok'] else 'DIFERENTE — investigar'} (latência varia).",
        "", "## Como reproduzir", "", "```bash",
        ".venv/bin/python scripts/ingerir_acervo_novo.py \\",
        "    --dir data/supplementary/legislation/federal-normas-leg \\",
        "    --db data/justino-fase5.db",
        ".venv/bin/python scripts/comparar_fase5_5_2.py --md docs/phase5-5.2-busca.md",
        "```", ""]
    return "\n".join(L)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="data/justino-fase5.db")
    ap.add_argument("--conjunto", default="eval/dataset/fase5_parafrases.jsonl")
    ap.add_argument("--md", default="")
    a = ap.parse_args()

    itens = [json.loads(l) for l in open(a.conjunto, encoding="utf8") if l.strip()]
    dev = [i for i in itens if i["divisao"] == "dev"]
    teste = [i for i in itens if i["divisao"] == "teste"]
    corpus = Corpus(a.db)
    if Lexical(corpus).sem_colunas:
        raise SystemExit("banco sem colunas por campo: reingira com scripts/ingerir_acervo_novo.py")
    lexicon = Lexicon.load()
    vars_ = variantes(corpus, lexicon)

    dev_res = {}
    for nome, (buscador, gate) in vars_.items():
        dev_res[nome] = {"medicao": av.medir(corpus, dev, buscador=buscador, gate=gate),
                         "latencia": latencia(buscador, dev)}
    # acentos: ranking idêntico com/sem acento na pergunta (baseline)
    base = Lexical(corpus)
    iguais = sum(1 for it in dev
                 if [h.unit_id for h in base.search(it["pergunta"], k=10)]
                 == [h.unit_id for h in base.search(sem_acento(it["pergunta"]), k=10)])
    # determinismo do combinado no dev
    buscador, gate = vars_["combinado"]
    det = json.dumps(av.medir(corpus, dev, buscador=buscador, gate=gate), sort_keys=True) == \
        json.dumps(dev_res["combinado"]["medicao"], sort_keys=True)
    # teste congelado: uma vez, baseline x combinado
    teste_res = {nome: av.medir(corpus, teste, buscador=vars_[nome][0], gate=vars_[nome][1])
                 for nome in ("baseline", "combinado")}
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=RAIZ,
                                capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:
        commit = "desconhecido"
    r = {"data": date.today().isoformat(), "commit_partida": commit,
         "maquina": f"{platform.system()} {platform.machine()}, Python {platform.python_version()}",
         "dev": dev_res, "teste": teste_res, "acentos_iguais": iguais,
         "determinismo_ok": det,
         "db_mb": round(Path(a.db).stat().st_size / 1e6, 1),
         "memoria_max_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)}
    if a.md:
        Path(a.md).write_text(relatorio_md(r), encoding="utf8")
        print(f"relatório gravado em {a.md}")
    resumo = {nome: v["medicao"]["geral"] for nome, v in dev_res.items()}
    print(json.dumps({"dev": resumo,
                      "dev_por_categoria": {n: dev_res[n]["medicao"]["por_categoria"]
                                            for n in ("baseline", "combinado")},
                      "teste": {n: teste_res[n]["geral"] for n in teste_res},
                      "acentos_iguais": iguais, "determinismo_ok": det},
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
