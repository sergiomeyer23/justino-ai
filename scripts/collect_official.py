"""Coleta complementar de fontes OFICIAIS, com registro de proveniência (URL, data/hora, SHA-256, tamanho).

Uso (a partir da raiz do projeto):
  python scripts/collect_official.py sapl --ano 2026 --out data/supplementary/legislation/cascavel-sapl [--limit N]
  python scripts/collect_official.py url  --url URL --out ARQUIVO          # PDF oficial avulso (ex.: súmulas do STJ, LOM consolidada)

Regras: só endereços informados pelo usuário/fonte oficial, 1 requisição por vez, pausa entre pedidos, sem contornar
login nem proteção anti-robô; se o servidor recusar, o script para e registra o erro.
Os arquivos baixados NÃO são versionados (ver .gitignore). Requer `pdftotext` (poppler) para extrair a camada de texto.
Os URLs dos PDFs do STJ e da LOM consolidada usados na coleta original não foram gravados em arquivo; informe-os em `url`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx

SAPL = "https://sapl.cascavel.pr.leg.br/api/norma/normajuridica/"
UA = {"User-Agent": "justino-ai-research/0.2 (coleta de textos oficiais)"}
PAUSE = 0.8


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def fetch(client: httpx.Client, url: str, dest: Path) -> dict:
    r = client.get(url, follow_redirects=True, timeout=60)
    r.raise_for_status()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(r.content)
    time.sleep(PAUSE)
    return {"url": url, "arquivo": dest.name, "http": f"{r.status_code} {r.headers.get('content-type', '')}", "bytes": len(r.content), "sha256": sha(dest),
            "coletado_em": datetime.now().astimezone().isoformat(timespec="seconds")}


def text_layer(pdf: Path) -> int:
    if not shutil.which("pdftotext"):
        return -1
    txt = pdf.with_suffix(".txt")
    subprocess.run(["pdftotext", "-layout", str(pdf), str(txt)], check=False)
    return len(txt.read_text(encoding="utf8", errors="replace").strip()) if txt.exists() else 0


def cmd_sapl(a):
    out = Path(a.out)
    rows, page = [], 1
    with httpx.Client(headers=UA) as c:
        while True:
            r = c.get(SAPL, params={"ano": a.ano, "page": page, "page_size": 100}, timeout=60)
            r.raise_for_status()
            j = r.json()
            (out).mkdir(parents=True, exist_ok=True)
            (out / f"sapl_{a.ano}_p{page}.json").write_text(json.dumps(j, ensure_ascii=False))
            rows += j["results"]
            if not j["pagination"]["next_page"]:
                break
            page += 1
            time.sleep(PAUSE)
        prov = []
        leis = [x for x in rows if x["__str__"].startswith("Lei Ordin")]
        for x in leis[: a.limit or None]:
            url = (x.get("texto_integral") or "").replace("http://", "https://")
            if not url:
                prov.append({"numero": int(x["numero"]), "erro": "sem texto_integral"})
                continue
            dest = out / "pdf" / f"lei-{int(x['numero'])}-{a.ano}.pdf"
            try:
                p = fetch(c, url, dest)
            except httpx.HTTPError as e:
                prov.append({"numero": int(x["numero"]), "url": url, "erro": str(e)})
                continue
            p.update({"numero": int(x["numero"]), "sapl_id": x["id"], "data": x["data"], "ementa": x["ementa"], "chars_camada_texto": text_layer(dest)})
            prov.append(p)
    (out / f"sapl_leis_{a.ano}_downloads.json").write_text(json.dumps(prov, ensure_ascii=False, indent=1))
    print(f"{len(prov)} leis registradas")


def cmd_url(a):
    with httpx.Client(headers=UA) as c:
        p = fetch(c, a.url, Path(a.out))
    p["chars_camada_texto"] = text_layer(Path(a.out))
    Path(a.out).with_suffix(".proveniencia.json").write_text(json.dumps(p, ensure_ascii=False, indent=1))
    print(json.dumps(p, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("sapl")
    s.add_argument("--ano", type=int, default=2026)
    s.add_argument("--out", required=True)
    s.add_argument("--limit", type=int, default=0)
    u = sp.add_parser("url")
    u.add_argument("--url", required=True)
    u.add_argument("--out", required=True)
    a = ap.parse_args()
    {"sapl": cmd_sapl, "url": cmd_url}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
