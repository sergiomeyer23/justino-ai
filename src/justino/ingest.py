"""Pipeline de ingestão reproduzível: arquivos brutos -> SQLite (normas, unidades, trechos, FTS5).

Uso:  python -m justino.ingest --data data --db data/justino.db
O banco contém o acervo e NÃO deve ser versionado (ver .gitignore).
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import re
import sqlite3
import time
from pathlib import Path

from . import integrity
from . import ocr_ingest as oi
from . import segment as seg
from .consulta import tratado
from .legal import annotate_unit, norm_short_name

SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS norms(
  norm_id TEXT PRIMARY KEY, titulo TEXT, tipo TEXT, esfera TEXT, nivel INTEGER, numero TEXT, data TEXT,
  ementa TEXT, fonte TEXT, baixado_em TEXT, versao_texto TEXT, revogada TEXT, source_file TEXT, extra TEXT);
CREATE TABLE IF NOT EXISTS units(
  unit_id TEXT PRIMARY KEY, norm_id TEXT REFERENCES norms(norm_id), kind TEXT, label TEXT, heading TEXT,
  text TEXT, situacao TEXT, flags TEXT, meta TEXT);
CREATE TABLE IF NOT EXISTS chunks(
  chunk_id INTEGER PRIMARY KEY, unit_id TEXT REFERENCES units(unit_id), idx INTEGER, text TEXT, index_text TEXT,
  titulo TEXT, ementa TEXT, heading TEXT, rotulo TEXT, corpo TEXT, corpo_tratado TEXT, contexto TEXT);
CREATE TABLE IF NOT EXISTS remissoes(
  unit_id TEXT REFERENCES units(unit_id), tipo TEXT, mencao TEXT,
  destino_unit_id TEXT, resolvida INTEGER, motivo TEXT);
-- Fase 5.2: colunas por campo p/ BM25 com pesos. `index_text` continua sendo a
-- coluna da baseline (prefixo nome+rótulo+trecho); as demais só entram atrás de
-- flag em retrieval.Lexical. `corpo` é o trecho sem prefixo; `corpo_tratado` é a
-- cópia radicalizada (consulta.py). Fase 5.4: `heading` guarda a trilha
-- hierárquica completa e `contexto` a cópia indexável trilha+remissões
-- resolvidas (trilha.py); tabela `remissoes` guarda resolvidas e marcadas.
-- O texto oficial é `units.text`/`chunks.text`, nunca alterado por busca.
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(index_text, titulo, ementa, heading, rotulo, corpo, corpo_tratado, contexto,
  content='chunks', content_rowid='chunk_id', tokenize='unicode61 remove_diacritics 2');
CREATE TABLE IF NOT EXISTS sources(
  path TEXT PRIMARY KEY, sha256 TEXT, bytes INTEGER, role TEXT, note TEXT);
"""

MAX_CHARS = 700


def chunk_text(text: str, max_chars: int = MAX_CHARS) -> list[str]:
    """Quebra por linhas/sentenças sem passar de max_chars (exceto uma sentença inteira maior)."""
    pieces: list[str] = []
    for ln in text.split("\n"):
        ln = ln.strip()
        if not ln:
            continue
        if len(ln) <= max_chars:
            pieces.append(ln)
        else:
            sents = re.split(r"(?<=[.;:])\s+", ln)
            pieces.extend(sents)
    chunks, cur = [], ""
    for p in pieces:
        if cur and len(cur) + 1 + len(p) > max_chars:
            chunks.append(cur)
            cur = p
        else:
            cur = f"{cur}\n{p}" if cur else p
    if cur:
        chunks.append(cur)
    return chunks or [text.strip()]


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def read(path: str) -> str:
    return Path(path).read_text(encoding="utf8", errors="replace")


def load_raw(data: str):
    """Lê o acervo bruto recuperado do NotebookLM."""
    L = f"{data}/raw/legislation"
    J = f"{data}/raw/jurisprudence"
    norms: list[seg.Norm] = []
    units: list[seg.Unit] = []

    def add(res):
        norms.extend(res[0])
        units.extend(res[1])

    add(seg.segment_cf(f"{L}/01-constituicao-federal.md", read(f"{L}/01-constituicao-federal.md")))
    for f in sorted(glob.glob(f"{L}/02*.md")) + [f"{L}/06-leis-federais-tech-negocios.md", f"{L}/07-leis-federais-cotidiano-civel-penal.md", f"{L}/08-codigo-transito-e-licitacoes.md"]:
        add(seg.segment_frontmatter_file(f, read(f), "federal"))
    add(seg.segment_frontmatter_file(f"{L}/03-constituicao-parana.md", read(f"{L}/03-constituicao-parana.md"), "estadual"))
    add(seg.segment_pr_laws(f"{L}/04-leis-parana-2026.md", read(f"{L}/04-leis-parana-2026.md")))
    add(seg.segment_cascavel_laws(f"{L}/05-leis-cascavel-2026.md", read(f"{L}/05-leis-cascavel-2026.md")))
    lom_off = f"{data}/supplementary/legislation/cascavel-lom/lom.txt"
    if os.path.exists(lom_off):  # texto do PDF oficial baixado (o arquivo do acervo antigo continua preservado em raw/)
        add(seg.segment_lom_official("supplementary/legislation/cascavel-lom/lom.txt", read(lom_off)))
    else:
        add(seg.segment_lom(f"{L}/11-lei-organica-cascavel.md", read(f"{L}/11-lei-organica-cascavel.md")))
    add(seg.segment_stf_sv(f"{J}/09-sumulas-vinculantes-stf.md", read(f"{J}/09-sumulas-vinculantes-stf.md")))
    stj_units: list[seg.Unit] = []
    for f in ("10a-sumulas-stj-1-a-324.md", "10b-sumulas-stj-325-a-676.md"):
        stj_units += seg.segment_stj_sumulas(f"{J}/{f}", read(f"{J}/{f}"))[1]
    return norms, units, stj_units


def apply_stj_official(data: str, stj_units: list[seg.Unit]) -> tuple[list[seg.Unit], dict]:
    """Súmulas do STJ: texto oficial (PDF 05/12/2025) é a base; acervo do notebook só enriquece metadados."""
    p = f"{data}/supplementary/jurisprudence/stj-sumulas/verbetes.txt"
    audit = {"oficial": 0, "notebook": len(stj_units), "diferem_do_oficial": [], "canceladas_oficial": []}
    if not os.path.exists(p):
        return stj_units, audit
    off = seg.parse_stj_official(read(p))
    nb = {u.meta["numero"]: u for u in stj_units}
    out = []
    norm = lambda s: re.sub(r"[^a-z0-9]", "", __import__("unicodedata").normalize("NFKD", s.lower()).encode("ascii", "ignore").decode())
    for n in sorted(off):
        o = off[n]
        meta = {"numero": n, "vinculante": False, "tribunal": "STJ", "origem": "oficial_stj_2025-12-05", "cancelada": o["cancelada"], "status_oficial": o["status"]}
        area = ""
        if n in nb:
            meta.update({k: v for k, v in nb[n].meta.items() if k in ("orgao", "data_decisao")})
            area = nb[n].heading
            meta["no_acervo_notebook"] = True
            if norm(nb[n].text)[:200] not in norm(o["texto"]):
                audit["diferem_do_oficial"].append(n)
        else:
            meta["no_acervo_notebook"] = False
        if o["cancelada"]:
            audit["canceladas_oficial"].append(n)
        if o["status"] == "ALTERADA":
            audit.setdefault("alteradas_oficial", []).append(n)
        out.append(seg.Unit(f"STJ-SUM:{n}", "STJ-SUM", "sumula", f"Súmula {n} do STJ" + (f" ({o['status']})" if o["status"] else ""), area, o["texto"], meta))
    audit["oficial"] = len(off)
    audit["ausentes_no_notebook"] = [n for n in sorted(off) if n not in nb]
    return out, audit


def _ocr_for(data: str, doc_id: str, pdf_rel: str, nid: str, label: str):
    """Unidades + metadados vindos do pipeline de OCR, ou None se não houver OCR utilizável."""
    doc = oi.read_doc(f"{data}/ocr", doc_id)
    if doc is None or len(doc.texto.strip()) <= 300:
        return None
    return oi.units_from_ocr(nid, doc, label), oi.norm_extra(doc, pdf_rel), doc


def load_supplementary(data: str):
    """Complementos coletados em fontes oficiais (SAPL, Câmara, Diário Oficial de Cascavel), com proveniência.

    O texto dos PDFs vem do pipeline de OCR (`ocr.py`, texto nativo antes do OCR, página de origem por unidade).
    Se `data/ocr` não existir, cai para a camada de texto simples (comportamento da Fase 2).
    """
    norms: list[seg.Norm] = []
    units: list[seg.Unit] = []
    S = f"{data}/supplementary/legislation"
    SR = "supplementary/legislation"
    existing_ids = set()
    # 1) SAPL: metadados de todas as leis ordinárias de 2026 (ementa como unidade) + texto das que não estavam no acervo
    for f in sorted(glob.glob(f"{S}/cascavel-sapl/sapl_2026_p*.json")):
        for r in json.load(open(f))["results"]:
            if not r["__str__"].startswith("Lei Ordin"):
                continue
            n = int(r["numero"])
            nid = f"CAS-LEI-{n}-2026"
            existing_ids.add(nid)
            extra = {"pdf": r["texto_integral"], "origem": "sapl_api"}
            em = re.sub(r"\s+", " ", (r["ementa"] or "").strip())
            nunits = [seg.Unit(f"{nid}:ementa", nid, "ementa", "Ementa", "", em or f"Lei Ordinária nº {n}/2026")]
            got = _ocr_for(data, f"pdf__lei-{n}-2026", f"{SR}/cascavel-sapl/pdf/lei-{n}-2026.pdf", nid, "Texto do PDF (OCR/camada de texto)")
            if got:
                nunits += got[0]
                extra.update(got[1])
            else:
                txtf = f"{S}/cascavel-sapl/pdf/lei-{n}-2026.txt"
                if os.path.exists(txtf) and len(read(txtf).strip()) > 300:
                    nunits += seg.units_from_lines(nid, read(txtf).split("\n"), "Texto do PDF (camada de texto)")
            norms.append(seg.Norm(nid, f"Lei Ordinária Municipal (Cascavel/PR) nº {n}/2026", "Lei Ordinária", "municipal", 4, "supplementary/sapl", str(n), r["data"],
                                  (r["ementa"] or "").strip(), f"https://sapl.cascavel.pr.leg.br{r['link_detail_backend']}", "2026-12-21",
                                  "cadastro oficial SAPL (API); texto do PDF por OCR" if got else "cadastro oficial SAPL (API)", extra=extra))
            units += nunits
    # 2) Câmara: 15 leis ausentes no SAPL (PDF escaneado). Com OCR passam a ter texto; sem OCR, só a ementa do portal.
    lst = f"{S}/cascavel-camara/camara_list_2025_2026.json"
    if os.path.exists(lst):
        for r in json.load(open(lst)):
            nid = f"CAS-LEI-{r['numero']}-2026"
            if r["ano"] != 2026 or nid in existing_ids:
                continue
            m = re.search(r"\d{2}/\d{2}/\d{4} \d{2}:\d{2} (.*)$", r["bloco"])
            ementa = (m.group(1) if m else "").strip()
            ementa = re.split(r"Lei Ordinária Nº", ementa)[0].strip()
            extra = {"origem": "camara_portal"}
            nunits = [seg.Unit(f"{nid}:ementa", nid, "ementa", "Ementa (portal da Câmara)", "", ementa or f"Lei Ordinária nº {r['numero']}/2026")]
            got = _ocr_for(data, f"cascavel-pdf__lei-{r['numero']}-2026-camara", f"{SR}/cascavel-pdf/lei-{r['numero']}-2026-camara.pdf", nid, "Texto do PDF (OCR)")
            if got:
                nunits += got[0]
                extra.update(got[1])
            else:
                extra["sem_texto_integral"] = True
            norms.append(seg.Norm(nid, f"Lei Ordinária Municipal (Cascavel/PR) nº {r['numero']}/2026", "Lei Ordinária", "municipal", 4, "supplementary/camara", str(r["numero"]), "",
                                  ementa, r["url"], "2026-12-21",
                                  "portal da Câmara (listagem); PDF escaneado, texto por OCR" if got else "portal da Câmara (listagem); PDF é imagem sem texto, não transcrito", extra=extra))
            units += nunits
    # 3) Emendas à Lei Orgânica 29-32 (SAPL) e Leis Complementares municipais 139/140
    for f in sorted(glob.glob(f"{S}/cascavel-lom/Emenda_*.txt")):
        n = re.search(r"n_(\d+)\.txt", f).group(1)
        nid = f"CAS-ELO-{n}"
        stem = os.path.basename(f)[:-4]
        extra = {"altera": "CAS-LOM-1990"}
        got = _ocr_for(data, f"cascavel-lom__{stem}", f"{SR}/cascavel-lom/{stem}.pdf", nid, "Texto (OCR/camada de texto)")
        if got:
            nu = got[0]; extra.update(got[1])
        else:
            nu = seg.units_from_lines(nid, read(f).split("\n"), "Texto"); extra["ocr_ruidoso"] = True
        norms.append(seg.Norm(nid, f"Emenda à Lei Orgânica de Cascavel nº {n}", "Emenda à Lei Orgânica", "municipal", 2, f, n, "", "", "SAPL Cascavel", "2026-12-21",
                              "PDF oficial SAPL (texto)", extra=extra))
        units += nu
    for n in ("139", "140"):
        nid = f"CAS-LC-{n}"
        got = _ocr_for(data, f"cascavel-lom__Lei_Complementar_n_{n}", f"{SR}/cascavel-lom/Lei_Complementar_n_{n}.pdf", nid, "Texto (OCR)")
        if not got:
            continue
        m = re.search(r"LEI COMPLEMENTAR\s+N[ºO°o]?\s*" + n + r"\s*,?\s*DE\s+(\d{1,2})\s*[ºO°o]?\s+DE\s+(\w+)\s+DE\s+(\d{4})", got[2].texto, re.I)
        data_lei = ""
        if m:
            mes = oi_months().get(m.group(2).lower())
            data_lei = f"{m.group(3)}-{mes:02d}-{int(m.group(1)):02d}" if mes else ""
        norms.append(seg.Norm(nid, f"Lei Complementar Municipal (Cascavel/PR) nº {n}", "Lei Complementar", "municipal", 3, f"{SR}/cascavel-lom/Lei_Complementar_n_{n}.pdf", n, data_lei, "",
                              "SAPL Cascavel", "2026-12-21", "PDF oficial SAPL; texto por OCR", extra=got[1]))
        units += got[0]
    # 4) Atos publicados no Diário Oficial de Cascavel (edição inteira em PDF; recorta-se a lei)
    prov_f = f"{S}/cascavel-diario/provenance.json"
    if os.path.exists(prov_f):
        prov = json.load(open(prov_f))
        for ed in prov.get("edicoes", []):
            stem = ed["arquivo"][:-4]
            doc = oi.read_doc(f"{data}/ocr", f"cascavel-diario__{stem}")
            if doc is None:
                continue
            for ato in ed.get("atos", []):
                m = re.match(r"Lei nº ([\d.]+), de (\d\d)/(\d\d)/(\d{4})", ato["ato"])
                if not m:
                    continue
                num = m.group(1).replace(".", "")
                nid = f"CAS-LEI-{num}-{m.group(4)}"
                if nid in existing_ids:
                    continue
                ex = oi.extract_act(doc, num)
                if not ex:
                    continue
                pgs = {p["pagina"]: p for p in doc.pages}
                confs = [pgs[k]["confianca"] for k in range(ex["pagina_inicio"], ex["pagina_fim"] + 1) if k in pgs and pgs[k]["confianca"] is not None]
                us = seg.units_from_lines(nid, ex["linhas"], "Texto (recorte do Diário Oficial, OCR)")
                for u in us:
                    u.meta = {"ocr_doc": doc.doc_id, "pagina_inicio": ex["pagina_inicio"], "pagina_fim": ex["pagina_fim"], "metodo": "ocr" if confs else "nativo",
                              "confianca_min": round(min(confs), 1) if confs else None, "revisar": True}
                extra = oi.norm_extra(doc, f"{SR}/cascavel-diario/{ed['arquivo']}")
                extra.update({"origem": "diario_oficial", "extrato_de_edicao": True, "edicao": ed["edicao"], "data_edicao": ed["data"], "pdf_sha256": ed["sha256"]})
                norms.append(seg.Norm(nid, f"Lei Ordinária Municipal (Cascavel/PR) nº {int(num)}/{m.group(4)}", "Lei Ordinária", "municipal", 4, f"{SR}/cascavel-diario/{ed['arquivo']}", num,
                                      f"{m.group(4)}-{m.group(3)}-{m.group(2)}", "", prov["portal"], "2026-12-21",
                                      f"recorte do Diário Oficial de Cascavel, edição {ed['edicao']} ({ed['data']}); OCR", extra=extra))
                units += us
    return norms, units


def oi_months() -> dict:
    return {m: i + 1 for i, m in enumerate("janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split())} | {"marco": 3}


def build(data: str, db_path: str, with_supplementary: bool = True) -> dict:
    t0 = time.time()
    norms, units, stj_units = load_raw(data)
    stj_final, stj_audit = apply_stj_official(data, stj_units)
    units += stj_final
    norms.append(seg.STJ_NORM)
    if with_supplementary:
        sn, su = load_supplementary(data)
        have = {n.norm_id for n in norms}
        added = set()
        for n in sn:  # o complemento só entra se a norma NÃO existia no acervo recuperado (o original é preservado)
            if n.norm_id in have:
                continue
            norms.append(n)
            added.add(n.norm_id)
        units += [u for u in su if u.norm_id in added]
    con = write_db(norms, units, db_path)
    integ = integrity.apply_to_db(con, norms)
    integ_units = integrity.apply_unit_status(con)
    # proveniência dos arquivos
    for root in (f"{data}/raw", f"{data}/supplementary"):
        for p in sorted(glob.glob(f"{root}/**/*", recursive=True)):
            if os.path.isfile(p) and not p.endswith((".html",)):
                rel = os.path.relpath(p, data)
                con.execute("INSERT OR REPLACE INTO sources VALUES(?,?,?,?,?)", (rel, sha256_file(p), os.path.getsize(p), "raw" if "/raw/" in p or p.startswith(f"{data}/raw") else "supplementary", ""))
    con.commit()
    stats = {
        "normas": con.execute("SELECT COUNT(*) FROM norms").fetchone()[0],
        "unidades": con.execute("SELECT COUNT(*) FROM units").fetchone()[0],
        "trechos": con.execute("SELECT COUNT(*) FROM chunks").fetchone()[0],
        "segundos": round(time.time() - t0, 2),
        "stj": stj_audit,
        "classes_normativas": integ,
        "classes_unidades": integ_units,
    }
    con.close()
    return stats


def write_db(norms, units, db_path: str) -> sqlite3.Connection:
    """Grava normas, unidades, trechos e índice FTS5 (função separada para permitir testes com dados sintéticos)."""
    if os.path.exists(db_path):
        os.remove(db_path)
    con = sqlite3.connect(db_path)
    con.executescript(SCHEMA)
    byid = {}
    for n in norms:
        byid[n.norm_id] = n
        con.execute("INSERT OR REPLACE INTO norms VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (n.norm_id, n.titulo, n.tipo, n.esfera, n.nivel, n.numero, n.data, n.ementa, n.fonte, n.baixado_em, n.versao_texto, n.revogada, n.source_file, json.dumps(n.extra, ensure_ascii=False)))
    # Fase 5.4: remissões resolvidas/marcadas antes de gravar (contexto de busca)
    from .trilha import contexto_busca, resolver_remissoes

    validas = []
    seen_units = set()
    for u in units:
        if u.unit_id in seen_units or u.norm_id not in byid:
            continue
        seen_units.add(u.unit_id)
        validas.append(u)
    remissoes = resolver_remissoes(validas, byid)
    rem_por_unidade: dict[str, list] = {}
    for r in remissoes:
        rem_por_unidade.setdefault(r.unit_id, []).append(r)
        con.execute("INSERT INTO remissoes VALUES(?,?,?,?,?,?)",
                    (r.unit_id, r.tipo, r.mencao, r.destino_unit_id, int(r.resolvida), r.motivo))
    unidades_por_id = {u.unit_id: u for u in validas}
    cid = 0
    for u in validas:
        norm = byid[u.norm_id]
        situacao, flags = annotate_unit(norm, u)
        con.execute("INSERT INTO units VALUES(?,?,?,?,?,?,?,?,?)", (u.unit_id, u.norm_id, u.kind, u.label, u.heading, u.text, situacao, json.dumps(flags, ensure_ascii=False), json.dumps(u.meta, ensure_ascii=False)))
        short = norm_short_name(norm)
        contexto = contexto_busca(u, rem_por_unidade.get(u.unit_id, []), unidades_por_id, byid)
        for i, piece in enumerate(chunk_text(u.text)):
            cid += 1
            idx_text = f"{short} {u.label}. {piece}"
            con.execute("INSERT INTO chunks VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                        (cid, u.unit_id, i, piece, idx_text, norm.titulo or "", norm.ementa or "",
                         u.heading or "", u.label or "", piece, tratado(f"{u.label} {piece}"), contexto))
    con.execute("INSERT INTO chunks_fts(chunks_fts) VALUES('rebuild')")
    con.commit()
    return con


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    ap.add_argument("--db", default="data/justino.db")
    ap.add_argument("--no-supplementary", action="store_true")
    a = ap.parse_args()
    print(json.dumps(build(a.data, a.db, not a.no_supplementary), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
