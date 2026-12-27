"""Mede o verificador de afirmações (5.7) no conjunto eval/dataset/fase5_afirmacoes.jsonl.

  python scripts/avaliar_verificador.py            # imprime JSON com métricas por classe
Roda a medição duas vezes e confirma o mesmo resultado (determinístico).
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from justino.agent import Evidence  # noqa: E402
from justino.verificador import verificar_frase  # noqa: E402

DATASET = ROOT / "eval" / "dataset" / "fase5_afirmacoes.jsonl"


def medir() -> dict:
    itens = [json.loads(l) for l in DATASET.read_text(encoding="utf8").splitlines() if l.strip()]
    por_classe: dict[str, Counter] = defaultdict(Counter)
    erros = []
    for item in itens:
        evs = [Evidence(e["eid"], e["unit_id"], e["norma"], e["rotulo"], e["texto"], [], None)
               for e in item["evidencias"]]
        r = verificar_frase(item["frase"], evs)
        predito = "manter" if r["manter"] else "remover"
        acerto = predito == item["esperado"]
        por_classe[item["classe"]]["total"] += 1
        por_classe[item["classe"]]["acertos"] += acerto
        if not acerto:
            erros.append({"id": item["id"], "classe": item["classe"], "esperado": item["esperado"],
                          "predito": predito, "motivos": r["motivos"], "ancoragem": r["ancoragem"],
                          "nota": item["nota"]})
    total = sum(c["total"] for c in por_classe.values())
    acertos = sum(c["acertos"] for c in por_classe.values())
    # Precisão/revocação da remoção (a ação de segurança): remover frase ruim.
    ruins = [i for i in itens if i["esperado"] == "remover"]
    boas = [i for i in itens if i["esperado"] == "manter"]
    removidas_certo = sum(por_classe[c]["acertos"] for c in ("nao_sustentada", "contradita"))
    derrubadas_a_toa = por_classe["sustentada"]["total"] - por_classe["sustentada"]["acertos"]
    return {
        "total": total, "acertos": acertos, "acuracia": round(acertos / total, 4),
        "por_classe": {c: {"total": v["total"], "acertos": v["acertos"],
                           "acuracia": round(v["acertos"] / v["total"], 4)} for c, v in sorted(por_classe.items())},
        "remocao": {"precisao": round(removidas_certo / (removidas_certo + derrubadas_a_toa), 4) if removidas_certo + derrubadas_a_toa else None,
                    "revocacao": round(removidas_certo / len(ruins), 4)},
        "frases_boas_derrubadas_a_toa": derrubadas_a_toa, "de_boas": len(boas),
        "frases_ruins_que_passaram": len(ruins) - removidas_certo, "de_ruins": len(ruins),
        "erros": erros,
    }


if __name__ == "__main__":
    r1, r2 = medir(), medir()
    assert r1 == r2, "medição não determinística"
    print(json.dumps(r1, ensure_ascii=False, indent=2))
