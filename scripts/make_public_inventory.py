"""Gera docs/source-inventory.json (público) a partir do inventário privado local.

Mantém só os 19 arquivos jurídicos: nome, categoria, tamanho, linhas e SHA-256 do arquivo recuperado.
Remove: URL/ID do notebook, caminhos locais, conversas, personalidade e texto de qualquer fonte.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
src = json.loads((ROOT / "data/raw/source-inventory.private.json").read_text(encoding="utf8"))
keep = ["notebook_source_name", "category", "bytes", "chars_codepoints", "lines", "sha256", "status", "limitations"]
out = {
    "generated_from": "inventário privado local (não publicado)",
    "hash_note": "SHA-256 do arquivo recuperado por cópia da interface; pode diferir do original enviado à ferramenta de origem. Serve para detectar mudança local, não para provar identidade com o original.",
    "excluded_by_policy": "Conversas, texto de personalidade e URLs/IDs privados não constam deste inventário público.",
    "sources": [],
}
for s in src["sources"]:
    if s["kind"] != "source_md":
        continue
    row = {("file" if k == "notebook_source_name" else k): s[k] for k in keep}
    lim = row.get("limitations")
    if isinstance(lim, str):
        try:
            lim = json.loads(lim)
        except ValueError:
            pass
    row["limitations"] = lim
    out["sources"].append(row)
dest = ROOT / "docs" / "source-inventory.json"
dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf8")
print(len(out["sources"]), "fontes ->", dest.name)
