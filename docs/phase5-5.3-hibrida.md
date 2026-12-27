# Fase 5 · Tarefa 5.3 — RRF e reranqueamento leve

Data da medição: 2026-12-27. Commit de partida: `8edd7a4`. Plano: [`phase5-plan.md`](phase5-plan.md). 5.1: [`phase5-5.1-avaliacao.md`](phase5-5.1-avaliacao.md). 5.2: [`phase5-5.2-busca.md`](phase5-5.2-busca.md).

Ajuste **só no dev** (48 itens); teste congelado (48) medido uma única vez no fim, sem iterar. **Revisão jurídica: pendente.** Embeddings: MiniLM multilíngue (`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, Apache-2.0, o modelo atual do repo) sobre os trechos do acervo novo — inferência em lote, nenhum treino. Reranqueador: `Xenova/ms-marco-MiniLM-L-6-v2` (apache-2.0, licença compatível com uso comercial do dono; jina-reranker-v2 é CC-BY-NC e ficou fora). O multilíngue BAAI/bge-reranker-v2-m3-int8 (Apache-2.0) foi descartado por latência nesta máquina: 8,04 s para reranquear 30 trechos de uma pergunta (medido isolado), contra 1,0 s do ms-marco-MiniLM-L-6-v2 medido aqui — que é treinado em inglês (MS MARCO), limitação registrada na leitura do resultado. Latências com máquina carregada: ordem de grandeza, não ranking fino.

## Variantes no dev

| Variante | MRR@10 | Recall@5 | Recall@10 | Cobertura | Prec. abst. | Rev. abst. | Ref. exata top-1 | Ling. comum MRR | Ling. comum R@10 | Lat. mediana (ms) | Lat. p95 (ms) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| a_combinado_5.2 | 0,5545 | 0,6188 | 0,7688 | 0,625 | 0,2222 | 0,5 | 1,0 | 0,3947 | 0,6667 | 11,78 | 48,95 |
| b_denso_minilm | 0,2121 | 0,275 | 0,3625 | 0,4167 | 0,2143 | 0,75 | 0,0 | 0,1076 | 0,25 | 82,08 | 94,96 |
| c_hibrida_atual | 0,2963 | 0,325 | 0,475 | 0,5417 | 0,1818 | 0,5 | 0,1429 | 0,0521 | 0,1667 | 88,99 | 186,22 |
| d_rrf_lex3_den1 | 0,5732 | 0,7438 | 0,8562 | 0,6458 | 0,1765 | 0,375 | 1,0 | 0,4245 | 0,8333 | 97,18 | 199,24 |
| d_rrf_lex2_den1 | 0,5437 | 0,7188 | 0,8688 | 0,6667 | 0,1875 | 0,375 | 1,0 | 0,4106 | 0,8333 | 94,7 | 196,99 |
| d_rrf_lex1_den1 | 0,5493 | 0,6937 | 0,8313 | 0,6458 | 0,2353 | 0,5 | 1,0 | 0,4313 | 0,75 | 96,12 | 191,27 |
| d_rrf_lex1_den2 | 0,5399 | 0,6062 | 0,6813 | 0,6458 | 0,2353 | 0,5 | 1,0 | 0,3661 | 0,5 | 96,94 | 198,65 |
| e_rrf_rerank | 0,3317 | 0,3812 | 0,4313 | 0,7083 | 0,2143 | 0,375 | 1,0 | 0,0 | 0,0 | 1777,59 | 2969,2 |

## Custos medidos

- Re-embed do acervo inteiro: 22213 trechos, dim 384, 889,5 s de embedding (25,0 trechos/s) + 1,3 s de carga do modelo (download à parte, uma vez); matriz 32,5 MB; RSS de pico no build 773 MB.
- Índice: banco 84,8 MB + matriz de vetores 32,5 MB; cache de modelos em disco 2664,8 MB no total medido (inclui o reranqueador multilíngue descartado e blobs do download; o necessário para o padrão recomendado é só o MiniLM).
- Memória máxima do processo de medição: 981,8 MB. x86_64, 4 CPUs lógicas, Python 3.12.3.
- Caminho de volta: sem matriz/modelo, a busca cai para só palavras (combinado 5.2); reranqueador que falha devolve a ordem da base (`Reranked.falhou`).

## Dev por categoria — a_combinado_5.2

| Categoria | n | MRR@10 | Recall@5 | Recall@10 | Cobertura | Prec. abst. | Rev. abst. |
|---|---|---|---|---|---|---|---|
| contexto_dependente | 6 | 0,4127 | 0,5 | 0,6667 | 0,6667 | 0,0 | — |
| esfera_confundivel | 3 | 0,0714 | 0,0 | 0,5 | 1,0 | — | 0,0 |
| linguagem_comum | 12 | 0,3947 | 0,5 | 0,6667 | 0,3333 | 0,0 | — |
| norma_ausente | 7 | — | — | — | 0,4286 | 1,0 | 0,5714 |
| ocr_ruidoso | 2 | 1,0 | 1,0 | 1,0 | 0,0 | 0,0 | — |
| referencia_exata | 7 | 1,0 | 1,0 | 1,0 | 1,0 | — | — |
| sinonimo_juridico | 7 | 0,4276 | 0,5714 | 0,8571 | 0,8571 | 0,0 | — |
| vigencia | 4 | 0,7083 | 0,6875 | 0,6875 | 0,75 | 0,0 | — |

## Dev por categoria — d_rrf_lex3_den1

| Categoria | n | MRR@10 | Recall@5 | Recall@10 | Cobertura | Prec. abst. | Rev. abst. |
|---|---|---|---|---|---|---|---|
| contexto_dependente | 6 | 0,5 | 0,6667 | 0,75 | 0,5 | 0,0 | — |
| esfera_confundivel | 3 | 0,225 | 1,0 | 1,0 | 0,6667 | 0,0 | 0,0 |
| linguagem_comum | 12 | 0,4245 | 0,7083 | 0,8333 | 0,5 | 0,0 | — |
| norma_ausente | 7 | — | — | — | 0,5714 | 1,0 | 0,4286 |
| ocr_ruidoso | 2 | 1,0 | 1,0 | 1,0 | 0,0 | 0,0 | — |
| referencia_exata | 7 | 1,0 | 1,0 | 1,0 | 1,0 | — | — |
| sinonimo_juridico | 7 | 0,4549 | 0,5714 | 0,9286 | 1,0 | — | — |
| vigencia | 4 | 0,55 | 0,5625 | 0,5625 | 0,5 | 0,0 | — |

## Decisão

Regra definida antes de medir: candidata de maior MRR no dev só entra se MRR geral ≥ combinado, linguagem comum melhora, referência exata top-1 não cai; reranqueador precisa ainda ganhar ≥ 0,02 de MRR sobre o melhor RRF sem reranqueio.

**Decisão: d_rrf_lex3_den1 vira o padrão recomendado** via `JUSTINO_RETRIEVAL=C52_minilm` (com queda automática para só palavras 5.2 se matriz/modelo faltarem; o padrão do código continua `A` até o deploy levar o índice denso junto). Reranqueador não entra: o leve em inglês derrubou o MRR (0,5732→0,3317, linguagem comum 0,0) e o multilíngue custa ~8 s/pergunta nesta máquina. Denso sozinho (0,2121) e híbrida atual sem 5.2 (0,2963) ficam muito abaixo do combinado — o ganho vem de somar o denso com peso menor (3:1) à lexical já tratada, não de trocar de busca. Custo: latência mediana dev 11,78→97,18 ms e abstenção revocação dev 0,5→0,375 (responde mais, inclusive parte do que devia abster) — registrado, limiar do Gate não reajustado nesta tarefa.

Linguagem comum MRR dev: combinado 0,3947 → candidata 0,4245.

## Teste congelado (medido uma vez, sem ajuste)

| Variante | MRR@10 | Recall@5 | Recall@10 | Cobertura | Prec. abst. | Rev. abst. | Ref. exata top-1 |
|---|---|---|---|---|---|---|---|
| a_combinado_5.2 | 0,4609 | 0,5125 | 0,5833 | 0,5625 | 0,2857 | 0,75 | 0,8571 |
| d_rrf_lex3_den1 | 0,4209 | 0,5625 | 0,6333 | 0,5417 | 0,2727 | 0,75 | 0,8571 |

Determinismo: candidata no dev medida duas vezes, idêntica (latência varia). Leitura do teste: o ganho de MRR do dev não se repetiu no congelado (0,4609→0,4209), embora Recall@5/10 tenha subido (0,5125→0,5625; 0,5833→0,6333) com referência exata igual — generalização parcial, sem iterar sobre o teste; se o MRR do congelado pesar mais que o recall, o caminho de volta é `JUSTINO_RETRIEVAL=A52`.

## Como reproduzir

```bash
.venv/bin/python scripts/ingerir_acervo_novo.py --db data/justino-fase5.db
FASTEMBED_CACHE_PATH=data/cache/fastembed PYTHONPATH=src \
    .venv/bin/python -m justino.embed minilm data/justino-fase5.db
FASTEMBED_CACHE_PATH=data/cache/fastembed \
    .venv/bin/python scripts/comparar_fase5_5_3.py --rerank ms-marco-l6 --md docs/phase5-5.3-hibrida.md
```
