# Fase 5 · Baseline (acervo federal novo)

Data da medição: 2026-12-26. Commit de partida: `8ca2539` (o commit que grava esta baseline é o seguinte). Plano: [`phase5-plan.md`](phase5-plan.md).

## O que esta baseline é — e o que não é

O banco original (`data/justino.db`, acervo recuperado do NotebookLM: 245 normas, 10.237 unidades, 16.299 trechos) **não está neste clone**, só na máquina do Sérgio. Sem ele, a baseline completa das perguntas existentes não roda. Esta baseline mede o **acervo federal novo** coletado do normas.leg.br em 25/12/2026, ingerido num banco separado (`data/justino-fase5.db`, não versionado).

**Estes números não são comparáveis aos da Fase 2** (MRR@10 0,703 lexical): acervo, perguntas elegíveis e critério são outros. Eles servem de ponto de partida para as tarefas 5.2–5.4 sobre este acervo, e só.

## Como reproduzir

```bash
.venv/bin/python scripts/ingerir_acervo_novo.py \
    --dir data/supplementary/legislation/federal-normas-leg \
    --db data/justino-fase5.db
.venv/bin/python scripts/baseline_fase5.py --md docs/phase5-baseline.md
```

O segundo comando reconstrói o banco, mede duas vezes e regrava este relatório. Métricas e abstenções devem coincidir entre execuções; latência e memória variam.

## Acervo novo ingerido

- Arquivos: 86 normas federais; hash do acervo (SHA-256 de nome+hash de cada arquivo): `6d3ea412ed8efb9f0206bf29fd92dd65833cdcb32661dc87b2344bcda94565d7`
- Hash lógico do índice (unidades + cópia indexável): `a9ae9aa85865200f57747a4b29b220752818d04edb3b7f9f73c7e286249102ec`
- Unidades citáveis: 13093 (13007 artigos + 86 cabeçalhos); trechos indexados (chunks ≤700 caracteres): 22213; caracteres nas unidades: 9.312.727
- Banco: 44.7 MB. Linhas de metadado do documento-fonte descartadas na ingestão: 86 (não são texto de lei).
- Normas sem artigo reconhecido: BR-LEI-7357 (texto presente só como cabeçalho; segmentação a tratar na tarefa 5.4/OCR).
- Conferência manual (26/12/2026): a coleta contou 13.008 linhas `Art.`; a segmentação reconheceu 13.007 artigos. A diferença é o `Art. l97` do Código Penal (letra ele no lugar do 1, no texto-fonte), que caiu dentro do artigo anterior.
- Vigência: **não verificada** para todas as 86 normas. Presença no acervo não prova vigência; cada norma guarda fonte, arquivo e SHA-256 (tarefa 5.5).
- IDs no padrão do acervo original (`BR-LEI-8078:art.49`), para casar com as perguntas existentes. O parser antigo perdia o número em `tipo: Lei Ordinária` sem aspas; o adaptador `scripts/ingerir_acervo_novo.py` lê o frontmatter por chaves e reusa `segment.units_from_lines` + `ingest.write_db`. Texto oficial intacto.

## Perguntas existentes neste acervo

De 100 perguntas em `eval/dataset/questions.jsonl`, 37 de 100 unidades esperadas existem neste acervo. Elegíveis (todas as esperadas presentes): **29 perguntas** — o resto pede norma estadual, municipal, súmula ou norma federal fora das 86, e só é medível com o banco original.

Busca lexical FTS5/BM25 pura (padrão atual), k=10, nas 29 elegíveis: **MRR@10 0,4787 · Recall@5 0,7241 · Recall@10 0,7759 · nDCG@10 0,5499**.

| Split | n | MRR@10 | Recall@5 | Recall@10 |
|---|---|---|---|---|
| dev | 9 | 0,5148 | 0,7778 | 0,8889 |
| test | 20 | 0,4625 | 0,7 | 0,725 |

| Categoria | n | MRR@10 | Recall@10 |
|---|---|---|---|
| legislacao_federal | 24 | 0,5319 | 0,7917 |
| multiplas_jurisdicoes | 1 | 0,1667 | 0,5 |
| premissa_incorreta | 4 | 0,2375 | 0,75 |

Casos elegíveis sem a unidade esperada no top-10: 7 de 29.
- Q037 (legislacao_federal): esperava BR-DL-2848:art.157; top-3: BR-DL-2848:art.183, BR-DL-2848:art.156, BR-LEI-13869:art.1
- Q038 (legislacao_federal): esperava BR-LEI-13105:art.335; top-3: BR-LEI-13105:art.970, BR-LEI-13105:art.343, BR-LEI-13105:art.550
- Q039 (legislacao_federal): esperava BR-DL-3689:art.312; top-3: BR-LEI-11340:art.20, BR-LEI-13869:art.9, BR-LEI-13869:art.40
- Q040 (legislacao_federal): esperava BR-DL-5452:art.58; top-3: BR-DL-5452:art.233, BR-DL-5452:art.373, BR-DL-5452:art.225
- Q045 (legislacao_federal): esperava BR-LEI-13709:art.18; top-3: BR-LEI-13709:art.11, BR-LEI-13709:art.21, BR-LEI-13709:art.9
- Q068 (multiplas_jurisdicoes): esperava BR-CF1988:art.22, BR-LEI-9503:art.24; top-3: BR-LEI-9503:art.22, BR-LEI-9503:art.12, BR-LEI-9503:art.6
- Q088 (premissa_incorreta): esperava BR-LEI-8078:art.49; top-3: BR-LEI-10406:art.1417, BR-LEI-10257:art.27, BR-LEI-4591:art.67A

## Abstenção

Critério: `Gate` + `answer` com `min_cov=0.35` (limiar atual, não reajustado), sobre a busca lexical. Nas perguntas marcadas `sem_resposta_no_acervo` no conjunto original (10), o sistema se absteve em **5** e respondeu em 5 — esperado em parte: normas que faltavam no acervo original (ex.: Lei 14.133, Lei 11.101, Lei 8.429, Código Florestal) entraram no acervo novo, então parte dessas perguntas deixou de ser 'sem resposta'. Caso a caso:

| ID | Absteve? | Top-1 | Motivo |
|---|---|---|---|
| Q075 | não | BR-LEI-10257:art.7 | — |
| Q076 | não | BR-LEI-14133:art.32 | — |
| Q077 | sim | BR-DL-3689:art.700 | Súmula 700 do STJ não consta do acervo (número não consta do acervo). |
| Q078 | sim | BR-DL-5452:art.894 | Súmula Vinculante 90 do STF não consta do acervo (número não consta do acervo). |
| Q079 | não | BR-LEI-8429:art.10A | — |
| Q080 | não | BR-LEI-11101:art.64 | — |
| Q081 | não | BR-LEI-12651:art.12 | — |
| Q082 | sim | BR-LEI-10406:art.331 | Súmula 331 do TST não consta do acervo (súmulas do TST não estão no acervo). |
| Q083 | sim | BR-LEI-5172:art.82 | Os trechos recuperados cobrem pouco da pergunta; não há evidência suficiente no acervo. |
| Q084 | sim | BR-LEI-8036:art.20 | Lei (municipal) de Cascavel nº 7.500/2023 não consta do acervo (não consta do acervo nem é citada por nenhum d |

**Alerta:** Q075 (alíquota do IPTU em Cascavel, norma municipal ausente) foi respondida com BR-LEI-10257:art.7 em vez de abster — falha real de abstenção neste acervo, não explicada pelas normas novas.

Nas 29 elegíveis, abstenção indevida (deveria responder): 1.

## Latência e memória

- Busca lexical: mediana **66,711 ms**, p95 **217,772 ms** (100 perguntas x 5 repetições, k=10, nesta máquina: Linux x86_64, Python 3.12.3).
- Memória máxima do processo de medição: 67,6 MB (ru_maxrss).
- Latência é sensível à carga da máquina: em três execuções em 26/12/2026 a mediana variou de 13,2 ms a 66,7 ms e o p95 de 110,6 ms a 217,8 ms. Antes de comparar latência entre variantes (tarefa 5.3), repetir em máquina ociosa.
- Busca semântica/híbrida: **não medida** — não há matriz de embeddings para este acervo neste clone. Gerar vetores é reindexação (tarefa 5.3), não treinamento.

## Determinismo

Métricas e abstenções calculadas duas vezes no mesmo processo: idênticas. Latência e memória são as únicas grandezas que variam entre execuções.

## Bloqueios e próximos passos

- Baseline completa (todas as perguntas, esferas estadual/municipal, súmulas): exige o banco original ou a pasta `data/raw` da máquina do Sérgio, para juntar e deduplicar com este acervo sem perder proveniência.
- Tarefa 5.1 (paráfrases + negativos, dev/teste congelado) pode nascer sobre este acervo federal; categorias estadual/municipal/súmula esperam o banco original.
- Nenhum ajuste de peso, sinônimo ou limiar foi feito nesta rodada (baseline apenas).
