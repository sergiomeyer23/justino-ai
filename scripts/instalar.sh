#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
db=data/justino.db
dir=data/supplementary/legislation/federal-normas-leg
if [[ -e "$db" ]]; then
    echo "Banco já existente em $db. Preserve-o antes de reinstalar." >&2
    exit 1
fi
python3 -m venv .venv
py=.venv/bin/python
"$py" -m pip install -r requirements-lock.txt
"$py" -m pip install -e . --no-deps
(cd web && npm ci)
"$py" -u scripts/coletar_acervo.py --out "$dir"
tmp=$(mktemp -d data/instalar.XXXXXXXX)
trap 'rm -f "$tmp"/base.db{,-wal,-shm,-journal}; rmdir "$tmp"' EXIT
"$py" scripts/ingerir_acervo_novo.py --dir "$dir" --db "$tmp/base.db"
"$py" scripts/verificar_vigencia.py --aplicar "$tmp/base.db"
ln "$tmp/base.db" "$db"
if ! "$py" -m justino.semantica "$db"; then
    echo "Busca lexical anterior (BM25 e temas). Para tentar novamente: $py -m justino.semantica $db" >&2
fi
echo "Para iniciar, execute JUSTINO_LLM=none scripts/run_local.sh"
