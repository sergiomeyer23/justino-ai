#!/usr/bin/env python3
"""Pontua respostas contra o conjunto fixo de avaliação.

Uso: python scripts/avaliar_respostas.py respostas.jsonl
Cada linha de respostas.jsonl: {"id": "aval-01", "resposta": "..."}
Imprime acertos, falhas por caso e a nota final. Sem resposta = falha.
"""
import json
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[1]
CASOS = RAIZ / "avaliacao" / "perguntas-fixas.jsonl"


def pontuar(casos: list[dict], respostas: dict[str, str]) -> dict:
    falhas = []
    for caso in casos:
        resp = respostas.get(caso["id"], "")
        baixo = resp.lower()
        problemas = []
        if not resp.strip():
            problemas.append("sem resposta")
        for termo in caso.get("deve_conter", []):
            if termo.lower() not in baixo:
                problemas.append(f"faltou: {termo}")
        for termo in caso.get("nao_deve_conter", []):
            if termo.lower() in baixo:
                problemas.append(f"proibido presente: {termo}")
        if caso.get("abstencao_esperada") and "não há evidência suficiente" not in baixo:
            problemas.append("deveria abster-se")
        if problemas:
            falhas.append({"id": caso["id"], "tema": caso.get("tema", ""), "problemas": problemas})
    total = len(casos)
    return {"total": total, "acertos": total - len(falhas),
            "nota": round((total - len(falhas)) / total, 3) if total else 0, "falhas": falhas}


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    casos = [json.loads(l) for l in CASOS.read_text(encoding="utf8").splitlines() if l.strip()]
    respostas = {}
    for linha in pathlib.Path(sys.argv[1]).read_text(encoding="utf8").splitlines():
        if linha.strip():
            item = json.loads(linha)
            respostas[item["id"]] = item.get("resposta", "")
    resultado = pontuar(casos, respostas)
    print(json.dumps(resultado, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
