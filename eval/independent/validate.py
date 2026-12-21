"""Valida e divide o conjunto independente de perguntas (CSV de voluntários -> JSONL com split fixo).

  python eval/independent/validate.py perguntas.csv --out eval/independent/perguntas.jsonl

Divisão dev/test: determinística, por hash do id com sal FIXO e público; feita ANTES de qualquer medição e não
alterável depois (o id decide). 'test' só é usado para o relatório final; ajustes de sistema usam só 'dev'.
As referências esperadas são anotadas depois por jurista (campo `referencias`, fora deste script).
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
from pathlib import Path

PERFIS = {"leigo", "estudante_direito", "profissional_direito"}
TIPOS = {"informal", "erro_digitacao", "sem_termo_juridico", "referencia_errada", "informacao_insuficiente",
         "norma_revogada", "multiplas_fontes", "sem_resposta_no_acervo", "outro"}
SAL = "justino-independente-v1"
PCT_TEST = 60   # % das perguntas que vão para teste
PII = re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b|[\w.+-]+@[\w-]+\.[\w.]+|\(?\d{2}\)?\s?9?\d{4}-?\d{4}")


def split_of(qid: str) -> str:
    h = int(hashlib.sha256(f"{SAL}:{qid}".encode()).hexdigest(), 16) % 100
    return "test" if h < PCT_TEST else "dev"


def validate(rows: list[dict]) -> tuple[list[dict], list[str]]:
    out, erros, vistos = [], [], set()
    for i, r in enumerate(rows, start=2):
        q = (r.get("pergunta") or "").strip()
        if not q:
            continue                                   # linha de modelo vazia
        qid = (r.get("id") or "").strip()
        if not qid or qid in vistos:
            erros.append(f"linha {i}: id ausente ou repetido ({qid!r})")
            continue
        vistos.add(qid)
        if r.get("perfil") not in PERFIS:
            erros.append(f"linha {i}: perfil inválido ({r.get('perfil')!r})")
        if r.get("tipo") not in TIPOS:
            erros.append(f"linha {i}: tipo inválido ({r.get('tipo')!r})")
        if len(q) < 8 or len(q) > 600:
            erros.append(f"linha {i}: tamanho da pergunta fora de 8-600 caracteres")
        if PII.search(q):
            erros.append(f"linha {i}: parece conter dado pessoal (CPF, e-mail ou telefone); remova")
        out.append({"id": qid, "perfil": r["perfil"], "tipo": r["tipo"], "pergunta": q, "split": split_of(qid),
                    "referencias": [], "comportamento_esperado": None, "anotado_por_jurista": False})
    return out, erros


def main() -> None:
    src = Path(sys.argv[1])
    dst = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else src.with_suffix(".jsonl")
    with src.open(encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    out, erros = validate(rows)
    if erros:
        print("\n".join(erros))
        sys.exit(1)
    dst.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in out) + "\n", encoding="utf8")
    n_t = sum(1 for x in out if x["split"] == "test")
    print(f"{len(out)} perguntas ({n_t} test, {len(out) - n_t} dev) -> {dst}")


if __name__ == "__main__":
    main()
