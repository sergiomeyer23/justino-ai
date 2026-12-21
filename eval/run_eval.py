"""Avaliação comparativa A (lexical), B (semântica), C (híbrida RRF).

  python eval/run_eval.py run --system A|B_minilm|B_potion|C_minilm|C_potion   (um processo por sistema: memória isolada)
  python eval/run_eval.py run --system D+A|DL+A|D+C_minilm|DL+C_minilm        (Fase 3: referência direta [+ léxico])
  python eval/run_eval.py report                                              (lê eval/results/raw_*.json)
"""
from __future__ import annotations

import argparse
import json
import platform
import re
import resource
import sys
import time
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "justino.db"
RES = ROOT / "eval" / "results"
QS = ROOT / "eval" / "dataset" / "questions.jsonl"
K = 10


def load_questions(path=QS):
    return [json.loads(x) for x in open(path, encoding="utf8")]


def build_system(name, corpus):
    from justino.embed import MODELS
    from justino.retrieval import Dense, Hybrid, Lexical

    if "+" in name:        # variante D (Fase 3): D+A, D3+A (promove a norma citada em até 3 posições), D0+A (só busca direta), DL..+ = com léxico
        from justino.advanced import Directed

        pre, base = name.split("+", 1)
        m = re.fullmatch(r"D(L?)(\d*)", pre)
        if not m:
            raise ValueError(name)
        return Directed(build_system(base, corpus), corpus, use_lexicon=bool(m.group(1)), boost=int(m.group(2)) if m.group(2) else None)
    lex = Lexical(corpus)
    if name == "A":
        return lex
    kind, tag = name.split("_")
    den = Dense(corpus, str(ROOT / "data" / "index" / f"emb_{tag}.npy"), MODELS[tag], tag)
    return den if kind == "B" else Hybrid(lex, den)


def run(system, qpath=QS, out=None, db=None):
    from justino.retrieval import Corpus

    proc = psutil.Process()
    t0 = time.time()
    corpus = Corpus(str(db or DB))
    sysm = build_system(system, corpus)
    for w in ("aquecimento", "prazo prescricional", "art. 5"):  # aquecimento (carrega ONNX, caches)
        sysm.search(w, k=K)
    t_load = time.time() - t0
    rows = []
    for d in load_questions(qpath):
        t = time.perf_counter()
        hits = sysm.search(d["pergunta"], k=K)
        dt = (time.perf_counter() - t) * 1000
        rows.append({"id": d["id"], "ms": dt, "hits": [[h.unit_id, round(h.score, 6)] for h in hits]})
    info = {
        "sistema": system, "segundos_carga": round(t_load, 2), "rss_atual_mb": round(proc.memory_info().rss / 2**20),
        "rss_pico_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024), "python": platform.python_version(),
        "cpu_count": psutil.cpu_count(), "ram_total_mb": round(psutil.virtual_memory().total / 2**20),
    }
    out = out or RES / f"raw_{system.replace('+', '-')}.json"
    Path(out).write_text(json.dumps({"info": info, "rows": rows}, ensure_ascii=False))
    print(json.dumps(info))


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    r = sp.add_parser("run")
    r.add_argument("--system", required=True)
    r.add_argument("--questions", default=str(QS))
    r.add_argument("--out")
    r.add_argument("--db", help="banco alternativo (ex.: data/justino.phase2.db para comparar com a Fase 2)")
    sp.add_parser("report")
    a = ap.parse_args()
    if a.cmd == "run":
        run(a.system, a.questions, a.out, a.db)
    else:
        from report import make_report

        make_report()


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent))
    main()
