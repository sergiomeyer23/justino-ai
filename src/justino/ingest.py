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

from . import segment as seg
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
  chunk_id INTEGER PRIMARY KEY, unit_id TEXT REFERENCES units(unit_id), idx INTEGER, text TEXT, index_text TEXT);
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(index_text, content='chunks', content_rowid='chunk_id',
  tokenize='unicode61 remove_diacritics 2');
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


def load_supplementary(data: str):
    """Complementos coletados em fontes oficiais (SAPL, Câmara de Cascavel). Registrados com proveniência."""
    norms: list[seg.Norm] = []
    units: list[seg.Unit] = []
    S = f"{data}/supplementary/legislation"
    # 1) SAPL: metadados de todas as leis ordinárias de 2026 (ementa como unidade) + texto das que não estavam no acervo
    existing_ids = set()
    jf = glob.glob(f"{S}/cascavel-sapl/sapl_2026_p*.json")
    for f in sorted(jf):
        for r in json.load(open(f))["results"]:
            if not r["__str__"].startswith("Lei Ordin"):
                continue
            n = int(r["numero"])
            nid = f"CAS-LEI-{n}-2026"
            existing_ids.add(nid)
            txtf = f"{S}/cascavel-sapl/pdf/lei-{n}-2026.txt"
            norms.append(seg.Norm(nid, f"Lei Ordinária Municipal (Cascavel/PR) nº {n}/2026", "Lei Ordinária", "municipal", 4, "supplementary/sapl", str(n), r["data"],
                                  (r["ementa"] or "").strip(), f"https://sapl.cascavel.pr.leg.br{r['link_detail_backend']}", "2026-12-21", "cadastro oficial SAPL (API)",
                                  extra={"pdf": r["texto_integral"], "origem": "sapl_api"}))
            em = re.sub(r"\s+", " ", (r["ementa"] or "").strip())
            units.append(seg.Unit(f"{nid}:ementa", nid, "ementa", "Ementa", "", em or f"Lei Ordinária nº {n}/2026"))
            if os.path.exists(txtf):
                t = read(txtf)
                if len(t.strip()) > 300:
                    units += [u for u in seg.units_from_lines(nid, t.split("\n"), "Texto do PDF (camada de texto)")]
    # 2) Câmara: 15 leis ausentes no SAPL (PDF escaneado, sem camada de texto): só a ementa do portal
    lst = f"{S}/cascavel-camara/camara_list_2025_2026.json"
    if os.path.exists(lst):
        for r in json.load(open(lst)):
            nid = f"CAS-LEI-{r['numero']}-2026"
            if r["ano"] != 2026 or nid in existing_ids:
                continue
            m = re.search(r"\d{2}/\d{2}/\d{4} \d{2}:\d{2} (.*)$", r["bloco"])
            ementa = (m.group(1) if m else "").strip()
            ementa = re.split(r"Lei Ordinária Nº", ementa)[0].strip()
            norms.append(seg.Norm(nid, f"Lei Ordinária Municipal (Cascavel/PR) nº {r['numero']}/2026", "Lei Ordinária", "municipal", 4, "supplementary/camara", str(r["numero"]), "",
                                  ementa, r["url"], "2026-12-21", "portal da Câmara (listagem); PDF é imagem sem texto, não transcrito",
                                  extra={"origem": "camara_portal", "sem_texto_integral": True}))
            units.append(seg.Unit(f"{nid}:ementa", nid, "ementa", "Ementa (portal da Câmara)", "", ementa or f"Lei Ordinária nº {r['numero']}/2026"))
    # 3) Emendas à Lei Orgânica 29–32 (SAPL)
    for f in sorted(glob.glob(f"{S}/cascavel-lom/Emenda_*.txt")):
        n = re.search(r"n_(\d+)\.txt", f).group(1)
        nid = f"CAS-ELO-{n}"
        norms.append(seg.Norm(nid, f"Emenda à Lei Orgânica de Cascavel nº {n}", "Emenda à Lei Orgânica", "municipal", 2, f, n, "", "", "SAPL Cascavel", "2026-12-21",
                              "PDF oficial SAPL (texto)", extra={"altera": "CAS-LOM-1990", "ocr_ruidoso": True}))
        units += seg.units_from_lines(nid, read(f).split("\n"), "Texto")
    return norms, units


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
    cid = 0
    seen_units = set()
    for u in units:
        if u.unit_id in seen_units or u.norm_id not in byid:
            continue
        seen_units.add(u.unit_id)
        norm = byid[u.norm_id]
        situacao, flags = annotate_unit(norm, u)
        con.execute("INSERT INTO units VALUES(?,?,?,?,?,?,?,?,?)", (u.unit_id, u.norm_id, u.kind, u.label, u.heading, u.text, situacao, json.dumps(flags, ensure_ascii=False), json.dumps(u.meta, ensure_ascii=False)))
        short = norm_short_name(norm)
        for i, piece in enumerate(chunk_text(u.text)):
            cid += 1
            idx_text = f"{short} {u.label}. {piece}"
            con.execute("INSERT INTO chunks VALUES(?,?,?,?,?)", (cid, u.unit_id, i, piece, idx_text))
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
