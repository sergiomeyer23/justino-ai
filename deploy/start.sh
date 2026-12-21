#!/bin/sh
# Liga a API publicada: baixa o banco (privado), depois sobe só com código de acesso, sem modelo e sem registro de acessos.
set -eu
python /app/deploy/baixar_banco.py
# --no-access-log: o texto das consultas não pode parar em log (as pedidos vão no corpo do POST; mesmo assim, nada é registrado).
exec python -m uvicorn justino.api:app --host 0.0.0.0 --port "${PORT:-7860}" --no-access-log --log-level warning
