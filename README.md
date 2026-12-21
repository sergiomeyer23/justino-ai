# JUSTINO AI

**PT-BR** · [English below](#english)

Protótipo de pesquisa para **recuperar e citar** legislação (municipal, estadual, federal) e súmulas brasileiras, com avisos de vigência e capacidade de dizer "não encontrei". **Não é aconselhamento jurídico.** Toda saída deve ser conferida por profissional habilitado.

## Estado (Fase 2, 21/12/2026)

- Banco SQLite estruturado (241 normas, 10.079 unidades citáveis, 16.065 trechos) com índice FTS5.
- Três abordagens comparadas: **A** lexical (BM25), **B** semântica (embeddings multilíngues leves), **C** híbrida (RRF).
- Dataset de 100 perguntas, dividido em `dev` e `test`; referências conferidas por programa, **ainda sem revisão de jurista**.
- Resultado, resumido (detalhes e ressalvas em [`docs/phase2-report.md`](docs/phase2-report.md)):
  - no dataset principal, **A foi a melhor** (MRR@10 0,705); B ficou pior com folga estatística; C com MiniLM empatou com A (MRR@10 0,659; R@10 0,928 contra 0,883; intervalos incluem zero);
  - num conjunto pequeno em linguagem leiga (20 perguntas), B/C com MiniLM ficaram à frente de A, mas todos com desempenho baixo;
  - decisão provisória: **A como padrão**; embeddings não estão justificados por enquanto.
- **Atualidade não provada.** Não se afirma que o acervo esteja atualizado até 31/12/2026.

## O que o repositório contém (e o que não contém)

| Contém | Não contém, por decisão |
|---|---|
| código (`src/justino`), testes, scripts, esquema do banco, dataset e resultados de avaliação, documentação, inventário sanitizado das fontes | os **textos** do acervo jurídico (recuperado ou complementar), bancos de dados com o acervo, vetores, conversas e instruções de personalidade do projeto original, credenciais e caminhos locais |

O acervo precisa ser obtido das fontes oficiais (Planalto, STF, STJ, Assembleia Legislativa do Paraná, Câmara Municipal de Cascavel) e colocado em `data/raw/` e `data/supplementary/`. O inventário em [`docs/source-inventory.json`](docs/source-inventory.json) lista os arquivos esperados e seus SHA-256 (os arquivos recuperados podem diferir de uma nova coleta).

## Como rodar

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-lock.txt && .venv/bin/pip install -e . --no-deps
.venv/bin/python -m pytest -q                       # testes (dados sintéticos; o teste do dataset é pulado sem acervo)
.venv/bin/python -m justino.ingest --data data --db data/justino.db     # com o acervo em data/
.venv/bin/python -m justino.embed minilm            # opcional: vetores (≈10 min em 8 CPUs)
JUSTINO_DB=data/justino.db .venv/bin/uvicorn justino.api:app --host 127.0.0.1 --port 8000   # API local, sem autenticação
```

Avaliação: ver [`docs/environment.md`](docs/environment.md) e `eval/`.

## Documentação

[`docs/phase2-report.md`](docs/phase2-report.md) (relatório comparativo) · [`docs/phase2-evaluation-results.md`](docs/phase2-evaluation-results.md) (tabelas geradas) · [`docs/architecture-decisions.md`](docs/architecture-decisions.md) · [`docs/legal-sources-audit.md`](docs/legal-sources-audit.md) · [`docs/limitations.md`](docs/limitations.md) · [`docs/phase1-diagnosis.md`](docs/phase1-diagnosis.md) · [`docs/migration-report.md`](docs/migration-report.md)

Licença: ainda não definida (sem licença, todos os direitos reservados por padrão).

---

## English

Research prototype to **retrieve and cite** Brazilian legislation (municipal, state, federal) and court precedents ("súmulas"), with validity warnings and the ability to say "not found". **It is not legal advice.** A qualified professional must check every output.

### Status (Phase 2, 2026-12-21)

- Structured SQLite database (241 norms, 10,079 citable units, 16,065 chunks) with an FTS5 index.
- Three approaches compared: **A** lexical (BM25), **B** semantic (light multilingual embeddings), **C** hybrid (RRF).
- 100-question dataset split into `dev`/`test`; references verified by program, **not yet reviewed by a lawyer**.
- Summary of results (details and caveats in [`docs/phase2-report.md`](docs/phase2-report.md), written in Portuguese):
  - on the main dataset **A was best** (MRR@10 0.705); B was clearly worse; C with MiniLM tied with A (MRR@10 0.659; R@10 0.928 vs 0.883; confidence intervals include zero);
  - on a small lay-language set (20 questions) B/C with MiniLM were ahead of A, but all performed poorly;
  - provisional decision: **A is the default**; embeddings are not justified yet.
- **Currency is not proven.** The corpus is not claimed to be up to date through 2026-12-31.

### What the repository contains (and does not)

| Contains | Excluded by decision |
|---|---|
| source code, tests, scripts, DB schema, evaluation dataset and results, documentation, sanitized source inventory | the legal **texts** (recovered or supplementary), databases and vectors built from them, the original project's conversations and personality instructions, credentials, local paths |

Obtain the corpus from the official sources and place it under `data/raw/` and `data/supplementary/`. See [`docs/source-inventory.json`](docs/source-inventory.json) for expected files and SHA-256 hashes.

### Run

Same commands as above. Answers are **extractive** (verbatim excerpts with citations and warnings); no text-generating model is used, and **no corpus text is sent to external services** (embedding models are downloaded once and run locally).

License: not defined yet (all rights reserved by default).
