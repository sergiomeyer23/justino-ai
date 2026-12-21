#!/usr/bin/env bash
# Sobe o JUSTINO localmente: API (FastAPI) e interface (Next.js), só em 127.0.0.1.
# Uso: scripts/run_local.sh            (usa data/justino.db)
#      JUSTINO_LLM=none scripts/run_local.sh   (sem modelo: só o modo "trechos")
# Variáveis: JUSTINO_DB, JUSTINO_LLM, JUSTINO_API_PORT (8000), JUSTINO_WEB_PORT (3210)
set -euo pipefail
RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$RAIZ"

API_PORT="${JUSTINO_API_PORT:-8000}"
WEB_PORT="${JUSTINO_WEB_PORT:-3210}"
export JUSTINO_DB="${JUSTINO_DB:-$RAIZ/data/justino.db}"
export JUSTINO_BACKEND_URL="http://127.0.0.1:${API_PORT}"
export NEXT_TELEMETRY_DISABLED=1

[ -f "$JUSTINO_DB" ] || { echo "Banco não encontrado: $JUSTINO_DB (veja README: ingestão)"; exit 1; }
[ -x .venv/bin/uvicorn ] || { echo "Falta o ambiente Python (veja README)"; exit 1; }
[ -d web/node_modules ] || (cd web && npm ci)

# --no-access-log: consultas não devem parar em arquivo de log.
.venv/bin/uvicorn justino.api:app --host 127.0.0.1 --port "$API_PORT" --no-access-log &
API_PID=$!
trap 'kill "$API_PID" 2>/dev/null || true' EXIT INT TERM

(cd web && npm run build && exec npx next start -H 127.0.0.1 -p "$WEB_PORT") &
WEB_PID=$!
trap 'kill "$API_PID" "$WEB_PID" 2>/dev/null || true' EXIT INT TERM

echo "JUSTINO: http://127.0.0.1:${WEB_PORT}  (API em 127.0.0.1:${API_PORT}). Ctrl+C encerra."
wait -n "$API_PID" "$WEB_PID"
