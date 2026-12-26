# Fase 5 · Tarefa 5.2 — FTS5 com pesos por campo e consulta tratada

Data da medição: 2026-12-26. Commit de partida: `8149688`. Plano: [`phase5-plan.md`](phase5-plan.md). Baseline: [`phase5-baseline.md`](phase5-baseline.md). Avaliação: [`phase5-5.1-avaliacao.md`](phase5-5.1-avaliacao.md).

Cada mudança foi comparada **isolada** contra a baseline lexical da 5.1, **só na divisão dev** (48 itens) do conjunto de paráfrases. O teste congelado (48 itens) foi medido uma única vez no fim, sem iterar sobre ele. **Revisão jurídica: pendente** (sinônimos autorais, sem validação de jurista). Tudo atrás de flag, desligado por padrão: `Lexical(pesos=..., radical=..., lexicon=...)`, `Gate(lexicon=...)` e o roteamento `Directed` já existente. O texto oficial exibido não muda (teste byte a byte em `tests/test_fase5_5_2_busca.py`); tratamento só na cópia indexável. A baseline aqui é remedida no banco novo (colunas por campo mudam a estatística de comprimento do BM25): MRR@10 dev 0,2821 contra 0,2929 na 5.1 — a comparação válida é variante contra baseline no mesmo banco. Latências foram medidas com a máquina carregada e variam entre variantes de busca idêntica; servem como ordem de grandeza, não como ranking fino.

## Variantes isoladas no dev

| Variante | MRR@10 | Recall@5 | Recall@10 | Cobertura | Prec. abst. | Rev. abst. | Ref. exata top-1 | Lat. mediana (ms) | Lat. p95 (ms) |
|---|---|---|---|---|---|---|---|---|---|
| baseline | 0,2821 | 0,425 | 0,5062 | 0,5625 | 0,1429 | 0,375 | 0,4286 | 16,692 | 191,475 |
| pesos (1,1,1,1,1) | 0,2821 | 0,425 | 0,5062 | 0,5417 | 0,1364 | 0,375 | 0,4286 | 48,045 | 1003,281 |
| pesos (3,3,2,2,1) | 0,32 | 0,4562 | 0,5312 | 0,5208 | 0,1304 | 0,375 | 0,5714 | 10,578 | 112,695 |
| pesos (10,5,2,5,1) | 0,3242 | 0,4813 | 0,5312 | 0,5208 | 0,1304 | 0,375 | 0,5714 | 10,554 | 114,506 |
| radical | 0,269 | 0,375 | 0,4625 | 0,5625 | 0,0952 | 0,25 | 0,1429 | 11,451 | 97,208 |
| sinonimos | 0,4441 | 0,5875 | 0,7188 | 0,5 | 0,125 | 0,375 | 0,4286 | 15,65 | 168,207 |
| sinonimos+gate | 0,4441 | 0,5875 | 0,7188 | 0,6458 | 0,1765 | 0,375 | 0,4286 | 66,318 | 201,916 |
| roteamento | 0,3823 | 0,4813 | 0,5312 | 0,5833 | 0,15 | 0,375 | 1,0 | 18,018 | 177,907 |
| combinado | 0,5545 | 0,6188 | 0,7688 | 0,625 | 0,2222 | 0,5 | 1,0 | 22,978 | 184,374 |

Latência: 48 perguntas dev × 5 repetições, k=10, Linux x86_64, Python 3.12.3. Memória máxima do processo de medição: 54,4 MB. Banco reingerido com colunas por campo: 89,0 MB (era 44,7 MB só com `index_text`; o custo é a cópia por campo + tratada).

Acentos: tirar os acentos das 48 perguntas dev **quase não muda o ranking** (47/48 idênticos; a diferença restante é stopword acentuada na tokenização da consulta) — o tokenizer FTS5 `unicode61 remove_diacritics 2` já normalizava indexação e consulta. Nenhuma mudança necessária; registrado como verificado, não como ganho.

## Dev por categoria — baseline

| Categoria | n | MRR@10 | Recall@5 | Recall@10 | Cobertura | Prec. abst. | Rev. abst. |
|---|---|---|---|---|---|---|---|
| contexto_dependente | 6 | 0,0833 | 0,1667 | 0,3333 | 0,5 | 0,0 | — |
| esfera_confundivel | 3 | 0,125 | 0,5 | 0,5 | 1,0 | — | 0,0 |
| linguagem_comum | 12 | 0,0119 | 0,0 | 0,0833 | 0,0833 | 0,0 | — |
| norma_ausente | 7 | — | — | — | 0,5714 | 1,0 | 0,4286 |
| ocr_ruidoso | 2 | 1,0 | 1,0 | 1,0 | 0,0 | 0,0 | — |
| referencia_exata | 7 | 0,5464 | 0,7143 | 0,8571 | 0,8571 | 0,0 | — |
| sinonimo_juridico | 7 | 0,4857 | 0,8571 | 0,8571 | 1,0 | — | — |
| vigencia | 4 | 0,2917 | 0,5 | 0,5625 | 0,75 | 0,0 | — |

## Dev por categoria — combinado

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

## O que entrou, o que foi descartado

- **Pesos por campo (3,3,2,2,1): entrou (flag).** Melhora o geral e a referência exata no dev; pesos maiores (10,5,2,5,1) ganham pouco e derrubam mais o sinônimo jurídico, por isso o moderado. Ementa está vazia neste acervo e heading é fraco (só “TÍTULO I” etc.) — o ganho vem de título/rótulo; com ementa de verdade, remedir.
- **Acentos: já estava feito** pelo tokenizer; verificado, sem mudança.
- **Radicalização leve: descartada como padrão.** Isolada, piorou o geral e a referência exata no dev (ajudou só contexto_dependente). A cópia tratada continua gravada no índice (`corpo_tratado`) e a flag existe, para a 5.3 poder testar sem reingerir — mas não entra no combinado.
- **Sinônimos controlados: entrou (flag), maior ganho isolado.** Léxico v2 em `config/sinonimos.json` (54 entradas, justificativa por entrada, `pares_proibidos` validados na carga). O par perigoso que já estava no arquivo (prescrição expandindo para decadência) foi removido. Sem o Gate com léxico, a busca acha o trecho e o sistema abstém por vocabulário: por isso `sinonimos+gate` é a forma que entra.
- **Roteamento de referência exata: entrou.** `Directed` (refs.parse + busca direta) já existia e a API já o usava; a baseline da 5.1 media só a lexical. No dev ele leva a referência exata a top-1 perfeito — inclusive o caso “artigo 121 do Código Penal”, que a lexical entregava para outras leis. Linguagem comum continua na lexical preparada para a híbrida da 5.3; pergunta ambígua/sem evidência continua abstendo pelo Gate (min_cov=0,35, não reajustado).
- **Combinado** = roteamento + pesos + sinônimos + gate com léxico, atrás das mesmas flags. Não vira padrão do produto nesta tarefa: quem liga é a 5.3, comparando com a híbrida.

## Teste congelado (medido uma vez, sem ajuste)

| Variante | MRR@10 | Recall@5 | Recall@10 | Cobertura | Prec. abst. | Rev. abst. | Ref. exata top-1 |
|---|---|---|---|---|---|---|---|
| baseline | 0,2505 | 0,3625 | 0,475 | 0,5208 | 0,3043 | 0,875 | 0,1429 |
| combinado | 0,4609 | 0,5125 | 0,5833 | 0,5625 | 0,2857 | 0,75 | 0,8571 |

| Categoria | n | MRR@10 | Recall@5 | Recall@10 | Cobertura | Prec. abst. | Rev. abst. |
|---|---|---|---|---|---|---|---|
| contexto_dependente | 6 | 0,5185 | 0,5 | 0,5556 | 0,6667 | 0,0 | — |
| esfera_confundivel | 3 | 0,05 | 0,0 | 0,5 | 0,6667 | 1,0 | 1,0 |
| linguagem_comum | 12 | 0,125 | 0,1667 | 0,1667 | 0,1667 | 0,0 | — |
| norma_ausente | 7 | — | — | — | 0,2857 | 1,0 | 0,7143 |
| ocr_ruidoso | 2 | 1,0 | 1,0 | 1,0 | 0,5 | 0,0 | — |
| referencia_exata | 7 | 0,9286 | 1,0 | 1,0 | 1,0 | — | — |
| sinonimo_juridico | 7 | 0,4048 | 0,5714 | 0,5714 | 0,8571 | 0,0 | — |
| vigencia | 4 | 0,5982 | 0,625 | 1,0 | 0,75 | 0,0 | — |

Determinismo: combinado no dev medido duas vezes, idêntico (latência varia).

## Como reproduzir

```bash
.venv/bin/python scripts/ingerir_acervo_novo.py \
    --dir data/supplementary/legislation/federal-normas-leg \
    --db data/justino-fase5.db
.venv/bin/python scripts/comparar_fase5_5_2.py --md docs/phase5-5.2-busca.md
```
