# Ambiente experimental

Medido em 21/12/2026. Tudo roda em ambiente virtual Python (`.venv`), sem tocar no Python do sistema e **sem PostgreSQL**.

| Item | Valor |
|---|---|
| CPU / RAM | 8 núcleos / 7,5 GB |
| Python | 3.12.3 |
| SQLite | 3.45.1 com FTS5 |
| Dependências de execução | numpy 2.5.5, fastembed 0.10.0 (onnxruntime 1.32.0), psutil 7.2.2, fastapi 0.168.4, uvicorn 0.58.0, httpx 0.29.0 |
| Desenvolvimento | pytest 9.2.0 |
| Lista completa | `requirements-lock.txt` (saída de `pip freeze`) |

## Reproduzir

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-lock.txt && .venv/bin/pip install -e . --no-deps
# o acervo NÃO vem no repositório: coloque os arquivos em data/raw/ e data/supplementary/ (ver README)
.venv/bin/python -m justino.ingest --data data --db data/justino.db
.venv/bin/python -m justino.embed minilm && .venv/bin/python -m justino.embed potion
for s in A B_minilm B_potion C_minilm C_potion; do .venv/bin/python eval/run_eval.py run --system $s; done
.venv/bin/python eval/run_eval.py report && .venv/bin/python eval/bootstrap.py
.venv/bin/python -m pytest -q
```

A ingestão é determinística: reconstruir o banco gerou unidades e trechos idênticos, na mesma ordem (conferido). Isso importa porque os vetores dependem da ordem dos trechos; `Dense` recusa uma matriz com número de linhas diferente.

## Modelos de embedding

| Tag | Modelo | Dimensão | Observação |
|---|---|---|---|
| minilm | `paraphrase-multilingual-MiniLM-L12-v2` | 384 | lê até 128 tokens |
| potion | `potion-multilingual-128M` | 256 | modelo estático, muito rápido |

`multilingual-e5-large` foi descartado pelo consumo de RAM nesta máquina (não testado). Os modelos são baixados uma vez do Hugging Face; **nenhum texto do acervo é enviado a serviço externo**.

## Consumo medido

Ver `docs/phase2-report.md`, seção 4.
