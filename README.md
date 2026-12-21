# JUSTINO AI

**PT-BR** · [English below](#english)

Protótipo de pesquisa para **recuperar e citar** legislação (municipal, estadual, federal) e súmulas brasileiras, com avisos de vigência e capacidade de dizer "não encontrei". **Não é aconselhamento jurídico.** Toda saída deve ser conferida por profissional habilitado.

## Estado (Fase 4, 21/12/2026)

**Não é validado juridicamente.** Não houve revisão de jurista nem conjunto de perguntas independente. Detalhes e ressalvas em [`docs/phase3-report.md`](docs/phase3-report.md) e, para a interface, [`docs/phase4-report.md`](docs/phase4-report.md).

- **Interface web local (Fase 4)**, em `web/` (Next.js + TypeScript) ligada à API real: conversa, pesquisa direta no acervo, fontes rastreáveis (cada citação abre o dispositivo), filtro por esfera, avisos de vigência e de documento incompleto, tratamento de abstenção, feedback, histórico no navegador e painel de diagnóstico. Aviso fixo de que o projeto é **experimental, sem validação jurídica**. **Sem indicador de confiança** (não há metodologia validada). Só para uso local, sem deploy.

- Banco SQLite (245 normas, 10.237 unidades citáveis, 16.299 trechos), com FTS5 como linha de base.
- **OCR** de PDFs digitalizados (Tesseract, português): texto nativo primeiro, confiança registrada, nenhuma correção automática. 181 documentos, 555 páginas, 0 falhas; 33 documentos pedem revisão humana.
- **Integridade normativa:** presença no acervo e vigência são coisas separadas; nada é "vigente" só por estar no acervo. Vigência confirmada só para 20 normas federais; as demais ficam "não verificada".
- **Busca por referência** (lei, súmula, artigo) e **abstenção** com categorias: integral, parcial, apenas mencionada, ausente. A Lei 14.133 (só citada em outras normas) não é tratada como disponível.
- Em linguagem natural, **nenhuma alternativa superou a busca lexical de forma significativa** (MRR@10 0,703; híbrida 0,653, diferença não significativa; semântica pura 0,504, pior).
- **Agente com modelo de linguagem local** (Ollama, interface independente de provedor), com validação e abstenção antes do modelo. Avaliado só com `qwen2.5:1.5b`, que **provavelmente não é adequado** para uso jurídico (71% das respostas passam no validador; isso não mede correção jurídica). O segundo modelo local não carregou na memória disponível.
- Testes de segurança (21 casos, escritos pelo autor): 0 falhas, o que **não prova** segurança.
- **Atualidade não provada.** Não se afirma que o acervo esteja atualizado até 31/12/2026.

## O que o repositório contém (e o que não contém)

| Contém | Não contém, por decisão |
|---|---|
| código (`src/justino`), testes, scripts, esquema do banco, dataset e resultados de avaliação, documentação, inventário sanitizado das fontes | os **textos** do acervo jurídico (recuperado ou complementar), bancos de dados com o acervo, vetores, conversas e instruções de personalidade do projeto original, credenciais e caminhos locais |

O acervo precisa ser obtido das fontes oficiais (Planalto, STF, STJ, Assembleia Legislativa do Paraná, Câmara Municipal de Cascavel) e colocado em `data/raw/` e `data/supplementary/`. O inventário em [`docs/source-inventory.json`](docs/source-inventory.json) lista os arquivos esperados e seus SHA-256 (os arquivos recuperados podem diferir de uma nova coleta).

## Como rodar

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-lock.txt && .venv/bin/pip install -e . --no-deps
.venv/bin/python -m pytest -q                       # testes (dados sintéticos; o teste do banco real é pulado sem acervo)
.venv/bin/python -m justino.ingest --data data --db data/justino.db     # com o acervo em data/
.venv/bin/python -m justino.embed minilm            # opcional: vetores (≈10 min em 8 CPUs)
```

### Interface web (local)

Requisitos: Python do passo acima, Node 22+, banco `data/justino.db` (acervo obtido por você). Para respostas escritas por IA, o [Ollama](https://ollama.com) local com um modelo (padrão `qwen2.5:1.5b`); sem ele a interface funciona no modo "só trechos".

```bash
scripts/run_local.sh                # API em 127.0.0.1:8000 + interface em http://127.0.0.1:3210
JUSTINO_LLM=none scripts/run_local.sh   # sem modelo de linguagem
```

Variáveis: `JUSTINO_DB`, `JUSTINO_LLM` (`ollama:<modelo>` ou `none`), `JUSTINO_FEEDBACK_DB`, `JUSTINO_WEB_PORT`, `JUSTINO_API_PORT`. Em `web/`: `npm ci`, `npm test`, `npm run typecheck`, `npm audit`. Tudo escuta só em `127.0.0.1`; **não exponha na internet** (sem autenticação). Um exemplo de configuração está em `web/.env.example`.

Avaliação: ver [`docs/environment.md`](docs/environment.md) e `eval/`.

## Documentação

[`CHANGELOG.md`](CHANGELOG.md) (versões) · [`docs/lancar-versao.md`](docs/lancar-versao.md) (como lançar uma versão) · [`docs/deploy-gratis.md`](docs/deploy-gratis.md) (versão publicada gratuita, só trechos, com código de acesso) · [`docs/phase4-report.md`](docs/phase4-report.md) (interface) · [`docs/phase4-architecture.md`](docs/phase4-architecture.md) · [`docs/phase3-report.md`](docs/phase3-report.md) (relatório da Fase 3) · [`docs/phase3-integrity-report.md`](docs/phase3-integrity-report.md) · [`docs/phase2-report.md`](docs/phase2-report.md) (relatório comparativo) · [`docs/phase2-evaluation-results.md`](docs/phase2-evaluation-results.md) (tabelas geradas) · [`docs/architecture-decisions.md`](docs/architecture-decisions.md) · [`docs/legal-sources-audit.md`](docs/legal-sources-audit.md) · [`docs/limitations.md`](docs/limitations.md) · [`docs/phase1-diagnosis.md`](docs/phase1-diagnosis.md) · [`docs/migration-report.md`](docs/migration-report.md)

Licença: [Apache 2.0](LICENSE), **só para o código original** deste repositório. O acervo jurídico, as conversas e a personalidade do projeto original não são cobertos nem distribuídos (ver [`NOTICE`](NOTICE)).

---

## English

Research prototype to **retrieve and cite** Brazilian legislation (municipal, state, federal) and court precedents ("súmulas"), with validity warnings and the ability to say "not found". **It is not legal advice.** A qualified professional must check every output.

### Status (Phase 3, 2026-12-21)

**Not legally validated.** No lawyer review and no independent question set yet. Details (in Portuguese): [`docs/phase3-report.md`](docs/phase3-report.md).

- SQLite database (245 norms, 10,237 citable units, 16,299 chunks), FTS5 as the baseline.
- **OCR** for scanned PDFs (Tesseract, Portuguese): native text first, confidence recorded, no automatic correction. 181 documents, 555 pages, 0 failures; 33 documents need human review.
- **Normative integrity:** presence in the corpus and legal validity are separate; nothing is "in force" just because it is in the corpus. Validity confirmed for only 20 federal norms.
- **Reference lookup** (law, súmula, article) and **abstention** with explicit categories (full, partial, only mentioned, absent).
- On natural language, **no alternative beat lexical search significantly** (MRR@10 0.703; hybrid 0.653, not significant; pure semantic 0.504, worse).
- **Local LLM agent** (Ollama, provider-independent interface) with validation and abstention before the model. Evaluated with `qwen2.5:1.5b` only, which is **probably not adequate** for legal use (71% of answers pass the validator; that does not measure legal correctness). The second local model could not load in the available memory.
- Security tests (21 author-written cases): 0 failures, which **does not prove** security.
- **Currency is not proven.**

### What the repository contains (and does not)

| Contains | Excluded by decision |
|---|---|
| source code, tests, scripts, DB schema, evaluation dataset and results, documentation, sanitized source inventory | the legal **texts** (recovered or supplementary), databases and vectors built from them, the original project's conversations and personality instructions, credentials, local paths |

Obtain the corpus from the official sources and place it under `data/raw/` and `data/supplementary/`. See [`docs/source-inventory.json`](docs/source-inventory.json) for expected files and SHA-256 hashes.

### Web interface (Phase 4)
A local Next.js + TypeScript UI in `web/`, connected to the real FastAPI backend: chat, direct corpus search, traceable sources, sphere filters, validity/incomplete-document warnings, abstention handling, feedback, browser-local history and a diagnostics panel. It is **experimental and not legally validated**; it shows **no confidence score** (no validated methodology). Local only, no deployment; run `scripts/run_local.sh`. See `docs/phase4-report.md` (Portuguese).

### Run

Same commands as above. Answers are either **extractive** (verbatim excerpts with citations and warnings) or, optionally, generated by a **local** model (loopback only). **No corpus text is sent to external services** (embedding models are downloaded once and run locally).

License: [Apache 2.0](LICENSE), **original code only**. The legal corpus, the original conversations and the personality are not covered or distributed (see [`NOTICE`](NOTICE)).
