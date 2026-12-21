"""Liga a saída do pipeline de OCR (`ocr.py`) à construção do banco.

- lê `data/ocr/<doc_id>/manifest.json` e `page-NNN.txt` (texto escolhido por página);
- segmenta em unidades citáveis com o mesmo segmentador do restante do acervo;
- descobre em que página(s) cada unidade começa e termina;
- devolve metadados de proveniência (SHA-256 do PDF, motor, confiança, páginas a revisar).

Nada aqui corrige o texto: o que o OCR leu é o que entra, e o que o motor marcou como duvidoso
continua marcado (`revisar`).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from . import segment as seg

LOW_UNIT_CONF = 80.0  # abaixo disto a unidade recebe o aviso de ruído de OCR


@dataclass
class OcrDoc:
    doc_id: str
    manifest: dict
    pages: list[dict]   # {pagina, texto, metodo, confianca, revisar}

    @property
    def texto(self) -> str:
        return "\n".join(p["texto"] for p in self.pages)

    @property
    def completo(self) -> bool:
        return bool(self.manifest.get("completo", self.manifest.get("concluido") and not self.manifest.get("erros")))


def read_doc(ocr_root: str | Path, doc_id: str) -> OcrDoc | None:
    d = Path(ocr_root) / doc_id
    mp = d / "manifest.json"
    if not mp.exists():
        return None
    man = json.loads(mp.read_text(encoding="utf8"))
    if not man.get("concluido"):
        return None
    pages = []
    for e in man.get("paginas", []):
        f = d / f"page-{e['pagina']:03d}.txt"
        txt = f.read_text(encoding="utf8") if f.exists() else ""
        pages.append({"pagina": e["pagina"], "texto": txt, "metodo": e.get("metodo"),
                      "confianca": e.get("confianca"), "revisar": bool(e.get("revisar"))})
    return OcrDoc(doc_id, man, pages)


def _collapse(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def locate_pages(doc: OcrDoc, units: list[seg.Unit]) -> dict[str, dict]:
    """Página inicial/final de cada unidade, procurando o começo e o fim do texto da unidade no texto
    das páginas (com espaços normalizados). Se não achar, a unidade fica sem página (e isso é contado)."""
    big, starts = "", []
    for p in doc.pages:
        starts.append((len(big), p["pagina"]))
        big += _collapse(p["texto"]) + " "

    def page_at(off: int) -> int:
        pg = starts[0][1]
        for o, n in starts:
            if o <= off:
                pg = n
            else:
                break
        return pg

    out: dict[str, dict] = {}
    cursor = 0
    for u in units:
        t = _collapse(u.text)
        if len(t) < 12:
            continue
        a = big.find(t[:40], cursor)
        if a < 0:
            a = big.find(t[:40])
        if a < 0:
            continue
        b = big.find(t[-40:], a)
        end = (b + 40) if b >= 0 else (a + 40)
        p0, p1 = page_at(a), page_at(max(a, end - 1))
        cursor = a
        out[u.unit_id] = {"pagina_inicio": p0, "pagina_fim": p1}
    return out


def units_from_ocr(norm_id: str, doc: OcrDoc, header_label: str = "Texto (OCR/camada de texto)") -> list[seg.Unit]:
    units = seg.units_from_lines(norm_id, doc.texto.split("\n"), header_label)
    pos = locate_pages(doc, units)
    byp = {p["pagina"]: p for p in doc.pages}
    for u in units:
        info = pos.get(u.unit_id)
        meta = {"ocr_doc": doc.doc_id}
        if info:
            pgs = range(info["pagina_inicio"], info["pagina_fim"] + 1)
            meta.update(info)
            confs = [byp[n]["confianca"] for n in pgs if n in byp and byp[n]["confianca"] is not None]
            meta["metodo"] = "ocr" if confs else "nativo"
            meta["confianca_min"] = round(min(confs), 1) if confs else None
            meta["revisar"] = any(byp[n]["revisar"] for n in pgs if n in byp)
        else:
            meta["pagina_inicio"] = meta["pagina_fim"] = None
            meta["revisar"] = True   # sem página de origem identificada: marcar
        u.meta = meta
    return units


def norm_extra(doc: OcrDoc, pdf_rel: str) -> dict:
    m = doc.manifest
    return {
        "texto_ocr": True,
        "ocr": {"doc_id": doc.doc_id, "arquivo": pdf_rel, "sha256": m.get("sha256"), "motor": m.get("motor_ocr"),
                "paginas": m.get("n_paginas"), "paginas_ocr": m.get("n_ocr"), "paginas_nativas": m.get("n_nativo"),
                "confianca_media_ocr": m.get("confianca_media_ocr"), "paginas_revisar": m.get("revisar_paginas", []),
                "completo": doc.completo},
    }


def unit_needs_review(meta: dict) -> bool:
    if not meta:
        return False
    if meta.get("revisar"):
        return True
    c = meta.get("confianca_min")
    return c is not None and c < LOW_UNIT_CONF


# --- atos dentro de uma edição do Diário Oficial ----------------------------------------------

_RODAPE = re.compile(
    r"PARA CONFER[ÊE]NCIA|ESTE DOCUMENTO FOI ASSINADO|^POR MUNICIPIO DE|Rua Pernambuco|^Fax\b|Org[ãa]o Oficial Certificado|"
    r"d[áa] garantia da aut|atrav[ée]s do site|^MUNICIPIO DE CASCAVEL\s+Edi|^\s*P[áa]gina \d+ de \d+|^\s*[-—]?\s*\(\*",
    re.I)
_PROXIMO_ATO = re.compile(r"^\s*(LEI|DECRETO|PORTARIA|EDITAL|RESOLU[ÇC][ÃA]O|EXTRATO|AVISO)\b.{0,12}N[ºO°o]", re.I)
_DATA_ASSINATURA = re.compile(r"^\s*(Pal[áa]cio|Gabinete|Cascavel[,\s])", re.I)


def extract_act(doc: OcrDoc, numero: str, tipo_re: str = "LEI") -> dict | None:
    """Recorta de uma edição do Diário o texto de UMA lei (do título até a assinatura).

    Heurística, não verdade: devolve também as páginas e a lista de linhas descartadas como rodapé.
    O resultado deve ser conferido contra o PDF (por isso `revisar=True` no ingest).
    """
    digits = re.sub(r"\D", "", numero)
    # monta "7\.?\s?919" para 7919 (milhar opcional)
    num_re = (re.escape(digits[:-3]) + r"[\.\s]?" + re.escape(digits[-3:])) if len(digits) > 3 else re.escape(digits)
    start_re = re.compile(rf"^\s*{tipo_re}\s+N[ºO°o]?\s*{num_re}\s*,?\s*DE\b", re.I)
    lines: list[tuple[int, str]] = []
    for p in doc.pages:
        for ln in p["texto"].split("\n"):
            lines.append((p["pagina"], ln))
    i0 = next((i for i, (_, ln) in enumerate(lines) if start_re.match(ln)), None)
    if i0 is None:
        return None
    out: list[tuple[int, str]] = []
    descartadas = 0
    after_sign = None
    for j in range(i0, len(lines)):
        pg, ln = lines[j]
        if j > i0 and _PROXIMO_ATO.match(ln):
            break
        if _RODAPE.search(ln):
            descartadas += 1
            continue
        out.append((pg, ln))
        if after_sign is None and _DATA_ASSINATURA.match(ln):
            after_sign = 0
        elif after_sign is not None and ln.strip():
            after_sign += 1
            if after_sign >= 2:
                break
    pgs = [p for p, _ in out]
    return {"linhas": [ln for _, ln in out], "pagina_inicio": min(pgs), "pagina_fim": max(pgs), "rodape_descartado": descartadas}
