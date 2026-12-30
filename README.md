# JUSTINO AI

**PT-BR** · [English below](#english)

O Justino é um protótipo experimental que busca e cita trechos de leis e súmulas brasileiras disponíveis no seu acervo. Ele mostra as referências, avisa quando a vigência não foi verificada e sinaliza quando não consegue localizar o que foi citado. A versão publicada exige código de acesso e exibe trechos do acervo. O Justino ainda não passou por validação jurídica. Confira os trechos nas fontes oficiais e consulte um profissional habilitado antes de usá-los.

Para começar, siga a [instalação pública e consulta local](#instalação-pública-e-consulta-local).

## Histórico da Fase 4 (acervo privado, 21/12/2026)

**Não é validado juridicamente.** Não houve revisão de jurista nem conjunto de perguntas independente. Detalhes e ressalvas em [`docs/phase3-report.md`](docs/phase3-report.md) e, para a interface, [`docs/phase4-report.md`](docs/phase4-report.md).

- **Interface web local (Fase 4)**, em `web/` (Next.js + TypeScript) ligada à API real: conversa, pesquisa direta no acervo, fontes rastreáveis (cada citação abre o dispositivo), filtro por esfera, avisos de vigência e de documento incompleto, tratamento de abstenção, feedback, histórico no navegador e painel de diagnóstico. Aviso fixo de que o projeto é **experimental, sem validação jurídica**. **Sem indicador de confiança** (não há metodologia validada). Por padrão roda só no seu computador; existe também uma [versão publicada para convidados](docs/deploy-gratis.md), só com trechos.

- Banco SQLite (245 normas, 10.237 unidades citáveis, 16.299 trechos), com FTS5 como linha de base.
- **OCR** de PDFs digitalizados (Tesseract, português): texto nativo primeiro, confiança registrada, nenhuma correção automática. Em palavras simples: os PDFs que eram imagem viraram texto por leitura automática, que pode errar letras. 181 documentos e 555 páginas processados com 0 erros de execução (isso não diz que o texto está fiel); 156 normas carregam marcador de ruído de OCR (confiança mínima 57,1, em tabela de anexo) e 33 documentos (97 páginas) pedem revisão humana.
- **Integridade normativa:** presença no acervo e vigência são coisas separadas; nada é "vigente" só por estar no acervo. Vigência confirmada só para 20 normas federais; as demais ficam "não verificada".
- **Busca por referência** (lei, súmula, artigo).
- **Presença no acervo** (o que se tem da norma citada): integral, parcial, apenas mencionada ou ausente. A Lei 14.133, só citada em outras normas, é "apenas mencionada" e não é tratada como disponível.
- **Abstenção** (quando o sistema não responde): sem evidência suficiente no acervo, ele diz que não encontrou. Ela também falha: o portão foi criado depois de ver o dataset e errou 2 de 12 perguntas sobre normas ausentes separadas para teste na Fase 2 (amostra pequena).
- **Busca em linguagem natural:** a busca por palavras continua a escolhida; nenhuma alternativa a superou de forma significativa. MRR@10 (quão no alto aparece o trecho certo; 1 é o melhor) de 0,703 na busca por palavras, 0,653 na híbrida (diferença não significativa) e 0,504 na semântica pura (pior), em **90 perguntas (dev + test) escritas pelo desenvolvedor, que repetem 76% das palavras do trecho certo, sem revisão jurídica**. Esse desenho favorece a busca por palavras; falta avaliação independente.
- **Resposta escrita por IA local** (Ollama, interface independente de provedor), com validação e abstenção antes do modelo. Avaliada só com `qwen2.5:1.5b`, um modelo pequeno que **não se mostrou adequado** para uso jurídico: nos testes da Fase 4, depois de o validador ficar mais rígido, as respostas foram descartadas, e as métricas da Fase 3 não foram refeitas. Hoje o que funciona é o modo **"só trechos"**. O segundo modelo local não carregou na memória disponível. Detalhes em [`docs/limitations.md`](docs/limitations.md).
- Testes de segurança (21 casos, escritos pelo autor): 0 falhas, o que **não prova** segurança (só mostra que esses 21 casos passaram).
- **Atualidade não provada.** Não se afirma que o acervo esteja atualizado até 31/12/2026.

## O que o repositório contém (e o que não contém)

| Contém | Não contém, por decisão |
|---|---|
| código (`src/justino`), testes, scripts, esquema do banco, dataset e resultados de avaliação, documentação, inventário sanitizado das fontes | os **textos** do acervo jurídico (recuperado ou complementar), bancos de dados com o acervo, vetores, conversas e instruções de personalidade do projeto original, credenciais e caminhos locais |

## Instalação pública e consulta local

Use Linux com Bash, Python 3.13 com venv e SQLite FTS5, Node 22+ com npm e acesso à internet. Na raiz de um clone limpo, execute uma vez

```bash
scripts/instalar.sh
```

O script instala as dependências em `.venv` e `web/node_modules`, coleta as **86 normas federais** do catálogo em normas.leg.br, cria o banco SQLite e aplica o registro de vigência versionado em `config/vigencia_federal.json`. A instalação não atualiza esse registro. Uma coleta parcial pode ser retomada repetindo o comando. O instalador preserva um banco já existente e encerra com aviso.

Na coleta testada foram 13.094 unidades e 22.225 trechos. A Lei do Cheque ficou sem artigos reconhecidos. A base pública inclui a Lei 14.133 e não inclui súmulas nem legislação estadual ou municipal. Os números históricos acima e o [inventário](docs/source-inventory.json) se referem à coleção privada.

O instalador baixa do Hugging Face o [multilingual-e5-small quantizado](https://huggingface.co/Xenova/multilingual-e5-small) e o tokenizador (cerca de 135 MB, SHA-256 verificado). Em CPU, reserve mais alguns minutos para indexar os artigos. Os arquivos ficam em `data/e5` ao lado do banco. A consulta roda localmente, sem chave, serviço pago ou envio de perguntas ao modelo remoto.

Se o download falhar ou o índice faltar ou divergir do banco, o servidor avisa no log e usa a busca lexical anterior (BM25 e expansão temática, mais sensível à formulação da pergunta). Para preparar um banco existente ou refazer o índice, execute `.venv/bin/python -m justino.semantica data/justino.db` e reinicie a API. Se houver erro de SHA-256, mova o arquivo indicado para fora de `data/e5` antes de repetir.

Para iniciar a API e a interface sem modelo gerador, execute

```bash
JUSTINO_LLM=none scripts/run_local.sh
```

Abra http://127.0.0.1:3210 após o build, escolha o modo de trechos e pergunte **artigo 49 do CDC**. Abra a fonte para conferir o texto. Para experimentar linguagem comum, tente “Pedi demissão e a empresa quer descontar o aviso prévio”. No modo de trechos, a busca combina BM25 com similaridade semântica entre o relato e o início dos artigos. Referências explícitas mantêm a busca dirigida. Pode omitir artigos ou mostrar trechos irrelevantes. Encerre com Ctrl+C.

Se a porta 8000 estiver ocupada, use `JUSTINO_API_PORT=18123 JUSTINO_LLM=none scripts/run_local.sh`. Para consultar diretamente a API na porta padrão, em outro terminal, execute

```bash
curl -sS http://127.0.0.1:8000/api/perguntar -H 'Content-Type: application/json' \
  -d '{"pergunta":"artigo 49 do CDC","modo":"trechos"}'
```

Para testar e medir a busca padrão sem servidor ou modelo gerador, use

```bash
.venv/bin/python -m pytest -q -rs
.venv/bin/python scripts/avaliar_busca.py
```

A avaliação usa o gabarito do diagnóstico de 30/12/2026. Conta o alvo entre as quatro fontes exibidas em 22 relatos, a primeira fonte em 5 referências e a abstenção em 10 perguntas sem fonte. Cinco testes de integração exigem a coleção privada e são pulados com a base pública.

Variáveis: `JUSTINO_DB`, `JUSTINO_LLM` (`ollama:<modelo>`, `externo:<modelo>` ou `none`; o externo é opcional, desligado por padrão e exige aceite — ver [`docs/modelo-externo.md`](docs/modelo-externo.md)), `JUSTINO_FEEDBACK_DB`, `JUSTINO_WEB_PORT`, `JUSTINO_API_PORT`. Em `web/`: `npm ci`, `npm test`, `npm run typecheck`, `npm audit`. No modo padrão tudo escuta só em `127.0.0.1` e **não há autenticação: não exponha na internet**. Para publicar para convidados (só trechos, código de acesso e limite por minuto, com `JUSTINO_PRODUCAO=1`), veja [`docs/deploy-gratis.md`](docs/deploy-gratis.md). Um exemplo de configuração está em `web/.env.example`.

Avaliação: ver [`docs/environment.md`](docs/environment.md) e `eval/`.

## Documentação

[`CHANGELOG.md`](CHANGELOG.md) (versões) · [`docs/lancar-versao.md`](docs/lancar-versao.md) (como lançar uma versão) · [`docs/deploy-gratis.md`](docs/deploy-gratis.md) (versão publicada gratuita, só trechos, com código de acesso) · [`docs/modelo-externo.md`](docs/modelo-externo.md) (IA externa opcional com pergunta limpa de identificadores) · [`docs/treinamento-personalidade.md`](docs/treinamento-personalidade.md) (personalidade que ensina simples, treino LoRA e licenças) · [`docs/plano-acervo.md`](docs/plano-acervo.md) (ampliação do acervo: fontes oficiais, volumes e ciclo de retreino) · [`docs/phase4-report.md`](docs/phase4-report.md) (interface) · [`docs/phase4-architecture.md`](docs/phase4-architecture.md) · [`docs/phase3-report.md`](docs/phase3-report.md) (relatório da Fase 3) · [`docs/phase3-integrity-report.md`](docs/phase3-integrity-report.md) · [`docs/phase2-report.md`](docs/phase2-report.md) (relatório comparativo) · [`docs/phase2-evaluation-results.md`](docs/phase2-evaluation-results.md) (tabelas geradas) · [`docs/architecture-decisions.md`](docs/architecture-decisions.md) · [`docs/legal-sources-audit.md`](docs/legal-sources-audit.md) · [`docs/limitations.md`](docs/limitations.md) · [`docs/phase1-diagnosis.md`](docs/phase1-diagnosis.md) · [`docs/migration-report.md`](docs/migration-report.md)

Licença: [uso não comercial](LICENSE), **só para o código original** deste repositório, a partir da 0.7.1: estudo e uso pessoal liberados; **uso comercial é exclusivo do titular** (Sérgio Gabriel Meyer Camargo), salvo autorização escrita dele. Versões até a 0.7.0 saíram sob Apache-2.0 e continuam sob ela para quem as pegou na época. O acervo jurídico, as conversas e a personalidade do projeto original não são cobertos nem distribuídos (ver [`NOTICE`](NOTICE)).

---

## English

Justino is an experimental prototype that searches and quotes excerpts of Brazilian laws and court precedents ("súmulas") available in its corpus. It shows the references, warns when validity has not been verified and says when it cannot locate what was cited. The published version requires an access code and shows corpus excerpts. Justino has not been legally validated. Check the excerpts against official sources and consult a qualified professional before using them.

### Historical results (private corpus, Phase 4, 2026-12-21)

**Not legally validated.** No lawyer review and no independent question set yet. Details (in Portuguese): [`docs/phase3-report.md`](docs/phase3-report.md).

- SQLite database (245 norms, 10,237 citable units, 16,299 chunks), FTS5 as the baseline.
- **OCR** for scanned PDFs (Tesseract, Portuguese): native text first, confidence recorded, no automatic correction. In plain words: image-only PDFs became text by automatic reading, which can get letters wrong. 181 documents and 555 pages processed with 0 execution errors (which says nothing about fidelity); 156 norms carry an OCR-noise flag (minimum confidence 57.1, in an annex table) and 33 documents (97 pages) need human review.
- **Normative integrity:** presence in the corpus and legal validity are separate; nothing is "in force" just because it is in the corpus. Validity confirmed for only 20 federal norms.
- **Reference lookup** (law, súmula, article).
- **Presence in the corpus** (what is held of the cited norm): full, partial, only mentioned, or absent. Law 14.133, only cited by other norms, is "only mentioned" and not treated as available.
- **Abstention** (when the system does not answer): without enough evidence in the corpus it says it found nothing. It also fails: the gate was built after seeing the dataset and got 2 of 12 held-out questions about absent norms wrong in Phase 2 (small sample).
- **Natural-language search:** keyword search remains the choice; no alternative beat it significantly. MRR@10 (how high the right excerpt ranks; 1 is best) of 0.703 for keyword search, 0.653 hybrid (not significant) and 0.504 pure semantic (worse), on **90 developer-written questions (dev + test) that repeat 76% of the target excerpt's words, with no legal review**. This setup favors keyword search; independent evaluation is pending.
- **Local LLM answers** (Ollama, provider-independent interface) with validation and abstention before the model. Evaluated only with `qwen2.5:1.5b`, a small model that **proved inadequate** for legal use: in Phase 4 tests, after the validator became stricter, its answers were discarded, and the Phase 3 metrics were not re-run. Today **"excerpts only"** mode is what works. The second local model did not fit in available memory.
- Security tests (21 author-written cases): 0 failures, which **does not prove** security (only that those 21 cases passed).
- **Currency is not proven.**

### What the repository contains (and does not)

| Contains | Excluded by decision |
|---|---|
| source code, tests, scripts, DB schema, evaluation dataset and results, documentation, sanitized source inventory | the legal **texts** (recovered or supplementary), databases and vectors built from them, the original project's conversations and personality instructions, credentials, local paths |

Run `scripts/instalar.sh` from a clean checkout to install the public corpus of 86 federal laws. It excludes local laws and court precedents. Start with `JUSTINO_LLM=none scripts/run_local.sh` and open http://127.0.0.1:3210.

### Web interface (Phase 4)
A local Next.js + TypeScript UI in `web/`, connected to the real FastAPI backend: chat, direct corpus search, traceable sources, sphere filters, validity/incomplete-document warnings, abstention handling, feedback, browser-local history and a diagnostics panel. It is **experimental and not legally validated**; it shows **no confidence score** (no validated methodology). By default it runs locally with no authentication (`scripts/run_local.sh`); do not expose it. A controlled publication for invited users (excerpts only, access code, rate limit, `JUSTINO_PRODUCAO=1`) is described in `docs/deploy-gratis.md`. See `docs/phase4-report.md` (Portuguese).

### Run

Same commands as above. Answers are either **extractive** (verbatim excerpts with citations and warnings) or, optionally, generated by a **local** model (loopback only). **No corpus text is sent to external services** (embedding models are downloaded once and run locally).

License: [non-commercial use](LICENSE), **original code only**, from 0.7.1 onward: study and personal use are allowed; **commercial use is reserved to the copyright holder** (Sérgio Gabriel Meyer Camargo) unless he authorizes it in writing. Versions up to 0.7.0 were published under Apache-2.0 and remain under it for those who obtained them at the time. The legal corpus, the original conversations and the personality are not covered or distributed (see [`NOTICE`](NOTICE)).
