"""Ingere o acervo federal novo (normas.leg.br) num banco SQLite/FTS5 separado.

Uso:
  .venv/bin/python scripts/ingerir_acervo_novo.py \
      --dir data/supplementary/legislation/federal-normas-leg \
      --db data/justino-fase5.db

Por que um adaptador, e não `justino.ingest.build`: o pipeline original lê o
acervo bruto do NotebookLM (`data/raw/...`), que não está neste clone. Os
arquivos novos têm frontmatter de uma linha com `tipo: Lei Ordinária` sem
aspas, que o parser antigo (`segment.parse_frontmatter`) não lê — ele para no
tipo e perde o número, gerando o mesmo norm_id para quase todas as leis.
Aqui o frontmatter é lido por chaves conhecidas, a segmentação reusa
`segment.units_from_lines` e a escrita reusa `ingest.write_db` (mesmo schema,
mesmo FTS5, texto oficial intacto; só a cópia indexável ganha o prefixo de
contexto que `write_db` já colocava).

Regras:
- norm_id no padrão do acervo original (BR-LEI-8078, BR-DL-2848, BR-LC-123,
  BR-CF1988), para as perguntas de avaliação existentes casarem por unit_id.
- A primeira linha do corpo, quando é metadado do documento-fonte (autor,
  datas ISO, contadores — lixo da conversão do normas.leg.br), é descartada e
  contada: não é texto de lei e pode conter nome de pessoa.
- Vigência NÃO é afirmada: presença no acervo não prova vigência. Cada norma
  guarda fonte, arquivo, SHA-256 e `vigencia: nao_verificada` em `extra`.
- O banco gerado fica em data/ e não é versionado (.gitignore).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from justino import segment as seg  # noqa: E402
from justino.ingest import sha256_file, write_db  # noqa: E402

CHAVES = ("titulo", "tipo", "numero", "data", "fonte", "baixado_em", "versao_texto")
_RE_CHAVE = re.compile(r"(?:^|\s)(" + "|".join(CHAVES) + r"):\s")
# linha de metadado do documento-fonte: contém timestamp ISO e contadores
_RE_LIXO = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")

TIPO_ID = {"Lei Ordinária": ("LEI", 4), "Lei Complementar": ("LC", 3),
           "Decreto-Lei": ("DL", 4), "Constituição": ("CF", 1)}


def parse_frontmatter_novo(linha: str) -> dict:
    """Lê `chave: valor` com valores sem aspas e com espaços (ex.: tipo: Lei Ordinária)."""
    marcas = list(_RE_CHAVE.finditer(linha))
    out: dict[str, str] = {}
    for i, m in enumerate(marcas):
        fim = marcas[i + 1].start() if i + 1 < len(marcas) else len(linha)
        valor = linha[m.end():fim].strip().strip('"')
        out[m.group(1)] = valor
    return out


def norm_id_de(fm: dict) -> tuple[str, int]:
    tipo = fm.get("tipo", "")
    if tipo == "Constituição":
        return "BR-CF1988", 1
    slug, nivel = TIPO_ID.get(tipo, ("LEI", 4))
    numero = re.sub(r"\D", "", fm.get("numero", ""))
    if not numero:
        raise ValueError(f"norma sem número no frontmatter: {fm.get('titulo')!r}")
    return f"BR-{slug}-{numero}", nivel


def segmentar_arquivo(path: Path) -> tuple[seg.Norm, list[seg.Unit], int]:
    """Um arquivo do acervo novo -> (norma, unidades, linhas de lixo removidas)."""
    linhas = path.read_text(encoding="utf8", errors="replace").split("\n")
    if not linhas or not linhas[0].startswith('titulo: "'):
        raise ValueError(f"{path.name}: primeira linha não é frontmatter titulo:")
    fm = parse_frontmatter_novo(linhas[0])
    nid, nivel = norm_id_de(fm)
    corpo = linhas[1:]
    lixo = 0
    while corpo and _RE_LIXO.search(corpo[0]):
        corpo = corpo[1:]
        lixo += 1
    units = seg.units_from_lines(nid, corpo, "Cabeçalho")
    artigos = sum(1 for u in units if u.kind == "artigo")
    extra = {
        "origem": "normas.leg.br (Congresso Nacional), coleta de 2026-12-25",
        "arquivo": path.name,
        "sha256": sha256_file(str(path)),
        "vigencia": "nao_verificada",
        "linhas_metadado_removidas": lixo,
    }
    if artigos == 0:
        extra["sem_artigos_reconhecidos"] = True
    norm = seg.Norm(nid, fm.get("titulo", ""), fm.get("tipo", ""), "federal", nivel,
                    str(path), fm.get("numero", ""), fm.get("data", ""), "",
                    fm.get("fonte", ""), fm.get("baixado_em", ""),
                    fm.get("versao_texto", ""), "", extra=extra)
    return norm, units, lixo


def hash_acervo(arquivos: list[Path]) -> str:
    """SHA-256 sobre (nome, sha256 do arquivo) ordenados: identifica o acervo exato."""
    h = hashlib.sha256()
    for p in sorted(arquivos, key=lambda x: x.name):
        h.update(p.name.encode("utf8"))
        h.update(bytes.fromhex(sha256_file(str(p))))
    return h.hexdigest()


def build(dir_acervo: str, db_path: str) -> dict:
    arquivos = sorted(Path(dir_acervo).glob("*.md"))
    if not arquivos:
        raise SystemExit(f"nenhum .md em {dir_acervo}")
    norms, units, lixo_total = [], [], 0
    for p in arquivos:
        norm, us, lixo = segmentar_arquivo(p)
        norms.append(norm)
        units += us
        lixo_total += lixo
    ids = [n.norm_id for n in norms]
    if len(set(ids)) != len(ids):
        dup = sorted({i for i in ids if ids.count(i) > 1})
        raise SystemExit(f"norm_id duplicado no acervo novo: {dup}")
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    con = write_db(norms, units, db_path)
    for p in arquivos:
        con.execute("INSERT OR REPLACE INTO sources VALUES(?,?,?,?,?)",
                    (p.name, sha256_file(str(p)), p.stat().st_size, "federal-normas-leg", ""))
    con.commit()
    stats = {
        "arquivos": len(arquivos),
        "hash_acervo": hash_acervo(arquivos),
        "normas": con.execute("SELECT COUNT(*) FROM norms").fetchone()[0],
        "unidades": con.execute("SELECT COUNT(*) FROM units").fetchone()[0],
        "artigos": con.execute("SELECT COUNT(*) FROM units WHERE kind='artigo'").fetchone()[0],
        "cabecalhos": con.execute("SELECT COUNT(*) FROM units WHERE kind='cabecalho'").fetchone()[0],
        "trechos": con.execute("SELECT COUNT(*) FROM chunks").fetchone()[0],
        "caracteres_unidades": con.execute("SELECT COALESCE(SUM(LENGTH(text)),0) FROM units").fetchone()[0],
        "linhas_metadado_removidas": lixo_total,
        "normas_sem_artigos": sorted(n.norm_id for n in norms if n.extra.get("sem_artigos_reconhecidos")),
        "db_bytes": os.path.getsize(db_path),
    }
    con.close()
    return stats


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="data/supplementary/legislation/federal-normas-leg")
    ap.add_argument("--db", default="data/justino-fase5.db")
    a = ap.parse_args()
    print(json.dumps(build(a.dir, a.db), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
