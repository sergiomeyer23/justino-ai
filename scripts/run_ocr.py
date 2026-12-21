"""Executa o pipeline de OCR sobre PDFs oficiais complementares.

Uso:
  python scripts/run_ocr.py triage  --src data/supplementary/legislation   # só classifica páginas
  python scripts/run_ocr.py run     --src data/supplementary/legislation --out data/ocr --workers 3

Os PDFs de origem não são modificados. A saída fica em --out (fora do git).
"""
from __future__ import annotations

import argparse
import json
import resource
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from justino import ocr


def find_pdfs(srcs: list[str]) -> list[Path]:
    out = []
    for s in srcs:
        out += sorted(Path(s).rglob("*.pdf"))
    return out


def doc_id_for(pdf: Path) -> str:
    return f"{pdf.parent.name}__{pdf.stem}"


def cmd_triage(a):
    rows = []
    for pdf in find_pdfs(a.src):
        try:
            n = ocr.pdf_pages(pdf)
            kinds = [ocr.classify_native(ocr.native_text(pdf, p))["tipo"] for p in range(1, n + 1)]
        except Exception as e:  # noqa: BLE001
            rows.append({"arquivo": str(pdf), "erro": str(e)[:200]})
            continue
        rows.append({"doc_id": doc_id_for(pdf), "paginas": n, **{k: kinds.count(k) for k in ("nativo_ok", "nativo_suspeito", "digitalizada")}})
    tot = {k: sum(r.get(k, 0) for r in rows) for k in ("paginas", "nativo_ok", "nativo_suspeito", "digitalizada")}
    docs_ocr = sum(1 for r in rows if r.get("digitalizada") or r.get("nativo_suspeito"))
    print(json.dumps({"documentos": len(rows), "documentos_com_ocr": docs_ocr, **tot, "erros": sum(1 for r in rows if "erro" in r)}, ensure_ascii=False))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf8")


def cmd_run(a):
    pdfs = find_pdfs(a.src)
    if a.limit:
        pdfs = pdfs[: a.limit]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    done, errs = [], []
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(ocr.process_pdf, p, out, doc_id_for(p)): p for p in pdfs}
        for i, f in enumerate(as_completed(futs), 1):
            p = futs[f]
            try:
                m = f.result()
                done.append(m)
                print(f"[{i}/{len(pdfs)}] {m['doc_id']}: {m.get('n_paginas')} pág, ocr={m.get('n_ocr')}, conf={m.get('confianca_media_ocr')}, erros={len(m['erros'])}", flush=True)
            except Exception as e:  # noqa: BLE001
                errs.append({"arquivo": str(p), "erro": str(e)[:300]})
                print(f"[{i}/{len(pdfs)}] ERRO {p.name}: {e}", flush=True)
    ru = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024
    summary = {"documentos": len(pdfs), "processados": len(done), "falhas_docs": errs,
               "paginas": sum(m.get("n_paginas", 0) for m in done), "paginas_ocr": sum(m.get("n_ocr", 0) for m in done),
               "documentos_incompletos": [m["doc_id"] for m in done if not m.get("completo")],
               "segundos": round(time.time() - t0, 1), "rss_max_filho_mb": round(ru, 1), "motor": ocr.tesseract_version()}
    (out / "run_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    t = sp.add_parser("triage")
    t.add_argument("--src", nargs="+", required=True)
    t.add_argument("--out", default="data/ocr/triage.json")
    r = sp.add_parser("run")
    r.add_argument("--src", nargs="+", required=True)
    r.add_argument("--out", default="data/ocr")
    r.add_argument("--workers", type=int, default=3)
    r.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    {"triage": cmd_triage, "run": cmd_run}[a.cmd](a)


if __name__ == "__main__":
    main()
