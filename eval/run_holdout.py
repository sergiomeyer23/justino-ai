"""Holdout: perguntas escritas DEPOIS de congelar o sistema (A + portão + τ do conjunto dev). Executar uma vez.

  python eval/run_holdout.py
Sistema congelado: busca lexical A, Gate, limiar de cobertura τ lido de eval/results/summary.json (escolhido no dev).
Guarda o hash dos módulos para provar que o código não mudou entre congelar e rodar.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from justino.answer import Gate, answer  # noqa: E402
from justino.retrieval import Corpus, Lexical  # noqa: E402

out_path = ROOT / "eval/results/holdout.json"
if out_path.exists():
    sys.exit("holdout já executado; não repetir (evita ajuste ao holdout). Apague o resultado só com justificativa registrada.")
tau = json.load(open(ROOT / "eval/results/summary.json"))["sistemas"]["A"]["abstencao"]["tau_escolhido_no_dev"]
corpus, gate = Corpus(str(ROOT / "data/justino.db")), None
gate = Gate(corpus)
lex = Lexical(corpus)
rows = []
for line in open(ROOT / "eval/holdout/questions.jsonl", encoding="utf8"):
    q = json.loads(line)
    hits = lex.search(q["pergunta"], k=10)
    a = answer(corpus, q["pergunta"], hits, gate, min_cov=tau)
    rel = {r["unit_id"] for r in q["referencias"]}
    top3 = [h.unit_id for h in hits[:3]]
    rows.append({"id": q["id"], "tipo": q["tipo"], "esperado": q["comportamento_esperado"], "abstem": a["abstem"], "motivo": a["motivo_abstencao"],
                 "top3": top3, "acerto_top3": bool(rel & set(top3)) if rel else None})
ab = [r for r in rows if r["esperado"] == "abster"]
rp = [r for r in rows if r["esperado"] == "responder"]
summ = {"tau": tau, "n_abster": len(ab), "abstencoes_corretas": sum(r["abstem"] for r in ab),
        "n_responder": len(rp), "abstencoes_indevidas": sum(r["abstem"] for r in rp),
        "controles_com_referencia_no_top3": sum(1 for r in rp if r["acerto_top3"]),
        "por_tipo": {t: f"{sum(r['abstem'] for r in ab if r['tipo'] == t)}/{sum(1 for r in ab if r['tipo'] == t)}" for t in sorted({r['tipo'] for r in ab})}}
hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()[:16] for p in sorted((ROOT / "src/justino").glob("*.py"))}
out_path.write_text(json.dumps({"resumo": summ, "linhas": rows, "hash_modulos": hashes}, ensure_ascii=False, indent=1))
print(json.dumps(summ, ensure_ascii=False, indent=1))
for r in rows:
    print(r["id"], r["esperado"], "ABSTEVE" if r["abstem"] else "respondeu", (r["motivo"] or "")[:70], r["top3"][:1])
