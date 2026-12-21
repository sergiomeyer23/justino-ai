"""Relatório AGREGADO de integridade normativa e de OCR (sem texto do acervo).

Lê data/justino.db (tabelas norm_status, unit_status) e data/ocr/*/manifest.json.
Saída: docs/phase3-integrity-report.md  (só números, classes e identificadores públicos).
"""
from __future__ import annotations

import argparse
import collections
import glob
import json
import re
import sqlite3
from pathlib import Path


def ocr_summary(ocr_dir: Path) -> dict:
    docs = [json.loads(Path(m).read_text(encoding="utf8")) for m in sorted(glob.glob(str(ocr_dir / "*" / "manifest.json")))]
    confs = [d["confianca_media_ocr"] for d in docs if d.get("confianca_media_ocr") is not None]
    tipos: collections.Counter = collections.Counter()
    rot = 0
    for d in docs:
        for pg in d.get("paginas") or []:
            tipos[pg.get("tipo")] += 1
            rot += 1 if pg.get("rotacao_aplicada") else 0
    return {
        "documentos": len(docs),
        "incompletos": [d["doc_id"] for d in docs if not d.get("completo")],
        "com_erro": [d["doc_id"] for d in docs if d.get("erros")],
        "paginas": sum(d.get("n_paginas", 0) for d in docs),
        "paginas_ocr": sum(d.get("n_ocr", 0) for d in docs),
        "paginas_nativas": sum(d.get("n_nativo", 0) for d in docs),
        "docs_com_ocr": len(confs),
        "conf_media": round(sum(confs) / len(confs), 1) if confs else None,
        "conf_min": min(confs) if confs else None,
        "docs_a_revisar": sum(1 for d in docs if d.get("revisar_paginas")),
        "paginas_a_revisar": sum(len(d.get("revisar_paginas", [])) for d in docs),
        "paginas_giradas": rot,
        "regra": sorted({d.get("regra_classificacao") for d in docs}),
    }


def gaps(con: sqlite3.Connection) -> dict:
    nums = sorted(int(r[0]) for r in con.execute("SELECT numero FROM norms WHERE norm_id LIKE 'CAS-LEI-%-2026' AND numero GLOB '[0-9]*'"))
    if not nums:
        return {}
    have = set(nums)
    return {"menor": nums[0], "maior": nums[-1], "presentes": len(nums), "faltando": [n for n in range(nums[0], nums[-1] + 1) if n not in have]}


def build(db: Path, ocr_dir: Path) -> str:
    con = sqlite3.connect(db)
    L: list[str] = ["# Fase 3: integridade normativa e OCR (relatório agregado)", "",
                    "Gerado por `scripts/integrity_report.py`. Contém só contagens e classes; nenhum texto do acervo.", ""]
    n = con.execute("SELECT COUNT(*) FROM norms").fetchone()[0]
    L += [f"## 1. Normas por classe ({n} normas)", "", "| Classe | Normas |", "|---|---|"]
    for cls, k in con.execute("SELECT classe, COUNT(*) FROM norm_status GROUP BY 1 ORDER BY 2 DESC"):
        L.append(f"| {cls} | {k} |")
    L += ["", "Nenhuma norma é `vigente_confirmada` por estar no acervo: a classe exige consulta registrada a fonte oficial (fonte e data).", ""]
    L += ["### Presença x vigência", "", "| Presença | Vigência | Normas |", "|---|---|---|"]
    for a, b, k in con.execute("SELECT presenca, vigencia, COUNT(*) FROM norm_status GROUP BY 1,2 ORDER BY 3 DESC"):
        L.append(f"| {a} | {b} | {k} |")
    L += ["", "### Marcadores", "", "| Marcador | Normas |", "|---|---|"]
    mc: collections.Counter = collections.Counter()
    for (m,) in con.execute("SELECT marcadores FROM norm_status"):
        for key in json.loads(m or "{}"):
            mc[key] += 1
    for key, k in mc.most_common():
        L.append(f"| {key} | {k} |")
    desat = [r[0] for r in con.execute("SELECT norm_id FROM norm_status WHERE marcadores LIKE '%texto_possivelmente_desatualizado%' ORDER BY 1")]
    L += ["", f"Textos federais possivelmente desatualizados (relação normativa posterior ao download): {', '.join(desat) or 'nenhum'}.", ""]
    try:
        L += ["## 2. Súmulas e dispositivos (por unidade)", "", "| Classe | Unidades |", "|---|---|"]
        for cls, k in con.execute("SELECT classe, COUNT(*) FROM unit_status GROUP BY 1 ORDER BY 2 DESC"):
            L.append(f"| {cls} | {k} |")
        L.append("")
    except sqlite3.OperationalError:
        pass
    g = gaps(con)
    if g:
        L += ["## 3. Legislação municipal de Cascavel 2026 (lacunas de numeração)", "",
              f"Faixa {g['menor']} a {g['maior']}: {g['presentes']} leis presentes; lacunas: {', '.join(map(str, g['faltando'])) or 'nenhuma'}.",
              "Uma lacuna pode ser lei que não existe, não publicada ou não coletada; o relatório não distingue esses casos.", ""]
    ex = con.execute("SELECT norm_id FROM norms WHERE extra LIKE '%extrato_de_edicao%' ORDER BY 1").fetchall()
    if ex:
        L += ["### Normas extraídas de edição do Diário Oficial (recorte automático, conferir contra o PDF)", "", ", ".join(r[0] for r in ex), ""]
    if ocr_dir.exists():
        o = ocr_summary(ocr_dir)
        L += ["## 4. OCR", "", "| Item | Valor |", "|---|---|"]
        for k in ("documentos", "paginas", "paginas_nativas", "paginas_ocr", "paginas_giradas", "docs_com_ocr", "conf_media", "conf_min", "docs_a_revisar", "paginas_a_revisar", "regra"):
            L.append(f"| {k} | {o[k]} |")
        L.append(f"| documentos incompletos | {len(o['incompletos'])} {o['incompletos'] or ''} |")
        L.append(f"| documentos com erro | {len(o['com_erro'])} {o['com_erro'] or ''} |")
        L.append("")
    return re.sub(r"\n{3,}", "\n\n", "\n".join(L)) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="data/justino.db")
    ap.add_argument("--ocr", default="data/ocr")
    ap.add_argument("--out", default="docs/phase3-integrity-report.md")
    a = ap.parse_args()
    Path(a.out).write_text(build(Path(a.db), Path(a.ocr)), encoding="utf8")
    print("gravado", a.out)


if __name__ == "__main__":
    main()
