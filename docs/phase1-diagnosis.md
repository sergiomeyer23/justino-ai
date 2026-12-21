# Fase 1: Diagnóstico e arquitetura do JUSTINO independente

Data: 21/12/2026 (documento da Fase 1, mantido como foi escrito; a Fase 2 está em `phase2-report.md`). Só medições reais feitas nesta máquina; o que não foi medido está marcado.

## 1. Princípio

"Toda resposta jurídica deve ser fundamentada em evidências identificáveis, verificáveis e rastreáveis." Cada resposta deve apontar o trecho, a norma, o artigo e a data de coleta. Se a base não sustenta, o JUSTINO diz que não encontrou.

## 2. Ambiente medido

| Item | Valor |
|---|---|
| RAM | 7,5 GB total; cerca de 1,6 GB livre / 3,5 GB disponível no momento da checagem final (oscila) |
| CPU | 8 núcleos |
| Disco | 92 GB |
| Python | 3.12.3 |
| Node | 22.23.5 |
| Ollama | modelos `qwen2.5:1.5b` e `qwen2.5vl:3b` |
| SQLite | 3.45.1 com FTS5 |
| Não instalado | PostgreSQL (e pgvector), CLI sqlite3, bibliotecas de embedding |

## 3. Acervo (medido)

- 19 arquivos jurídicos: 16 de legislação (6,71 MB) e 3 de jurisprudência (478 KB), cerca de 6,8 milhões de caracteres, 40.080 linhas.
- Conversas (53,7 KB) e personalidade (2,1 KB) ficam fora do índice jurídico.
- Estado: ver `docs/migration-report.md` (lacunas e defasagens).

## 4. Teste de viabilidade da busca por termos (medido, só biblioteca padrão)

Índice FTS5 por linha (`unicode61`, sem acento), 40.080 linhas:

- indexação: 0,33 s; banco: 15,3 MB;
- consultas de exemplo: 0,1 a 0,5 ms ("usucapião": 19 linhas; "intuito de lucro": 9; "adjudicação compulsória": 1; proximidade "direitos autorais": 33);
- **limitações vistas:** busca por linha perde frases que cruzam linhas; "súmula 239" retornou 0 porque o texto não está segmentado por unidade jurídica.

**Não medido:** qualidade de relevância, memória de pico do indexador final, e **todo o desempenho de embeddings** (sem dependências instaladas).

## 5. Arquitetura proposta (leve)

```
fontes oficiais ─> ingestão ─> validação ─> normalização ─> dedup ─> segmentação jurídica
                                                                         │
                          metadados (esfera, norma, artigo, vigência, coleta, hash)
                                                                         ▼
 pergunta ─> filtros (esfera/data) ─> busca híbrida ─> reordenação ─> montagem de contexto
              FTS5 (termos)  +  embeddings (opcional, após teste)          │
                                                                         ▼
                                  interface de LLM trocável ─> resposta com citações
                                                                         ▼
                                   verificador: toda afirmação aponta trecho? senão "insuficiente"
```

- **Backend:** Python + FastAPI. **Banco:** SQLite (FTS5 + tabelas de metadados). **Sem** PostgreSQL/pgvector agora.
- **Segmentação:** por artigo/parágrafo/inciso (leis) e por número de súmula; cada trecho guarda link para a norma e o texto oficial.
- **Recuperação híbrida:** termos primeiro (baseline), embeddings multilíngues só se o teste de recursos permitir e a avaliação mostrar ganho.
- **LLM:** interface independente de provedor. Não presumo que os modelos locais atuais (1,5B e 3B) deem conta de respostas jurídicas complexas; isso só se decide com avaliação.
- **Segurança:** texto de fonte é dado, não instrução (resistência a injeção de prompt); segredos em `.env`.
- **Frontend:** Next.js + TypeScript (Fase 5).
- **Personalidade:** instruções de personalidade em arquivo local, fora do repositório, carregadas como instrução do sistema.

## 6. Regras de skills consultadas

- `huyen-ai-engineering` (SKILL.md e patterns.md): "RAG vive do retriever; BM25/termo é baseline forte e barato, embedding só se a avaliação pedir; avaliar busca e geração separados" e "avaliação antes de adaptação: monte teu leaderboard privado com dados teus". Guiaram a ordem (FTS5 primeiro) e a Etapa 4. Não li o capítulo 6 completo.
- `kleppmann-ddia` (catálogo: dados confiáveis): guiou guardar hash, data de coleta e proveniência por fonte. Só li a linha do catálogo, não o SKILL.md.
- Nenhuma skill cobre RAG jurídico brasileiro nem corpora legais; as decisões jurídicas específicas (vigência, hierarquia de normas) vêm do acervo e da fonte oficial, não de livro. Sinal de livro novo para a fila.

## 7. Plano da Fase 2 e Etapa 4 (não executados)

1. Segmentador por artigo/súmula com testes sobre os arquivos brutos; normalização que remove "Tab 1" e U+E907.
2. Conjunto de perguntas de teste feito pelo dono do projeto (com resposta esperada e norma-alvo).
3. Etapa 4: comparar com o NotebookLM em relevância, precisão de citação, fundamentação, fidelidade, reconhecimento de insuficiência, latência e memória, **só com números medidos**.

## 8. O que ainda impede dizer "pronto"

- Atualidade até 31/12/2026 não provada; STJ 650 a 676 ausentes; Cascavel com 20 números faltando na faixa.
- Licença das compilações de terceiros não verificada.
- Embeddings e modelo local sem teste.
