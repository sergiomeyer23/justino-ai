# Fase 5 · Tarefa 5.4 — trilha hierárquica e referências cruzadas

Data da medição: 2026-12-27. Commit de partida: `53e4d80`. Plano: [`phase5-plan.md`](phase5-plan.md). 5.3: [`phase5-5.3-hibrida.md`](phase5-5.3-hibrida.md).

Ajuste **só no dev** (48 itens); teste congelado (48) medido uma única vez no fim, sem iterar. **Revisão jurídica: pendente.** Texto oficial exibido não muda: o hash dos textos dos artigos é o mesmo antes/depois (`ec06309528b9`) e o nº de trechos também (22213), então a matriz densa da 5.3 continua válida. Trilha e remissões vivem só na cópia indexável (`heading`/`contexto`) e na tabela `remissoes`. Latências com máquina carregada: ordem de grandeza.

## Auditoria da trilha (acervo novo, 86 normas)

| | Antes (5.3) | Depois (5.4) |
|---|---|---|
| Artigos | 13007 | 13007 |
| Com algum heading | 12489 | 12489 |
| Com trilha descritiva (nome além do número) | 1781 | 11815 |
| Níveis médios na trilha | 1,91 | 2,69 |
| Artigos com parte na trilha | 71 | 4405 |
| Artigos com livro na trilha | 162 | 4635 |
| Artigos com título na trilha | 1689 | 9620 |
| Artigos com capítulo na trilha | 7302 | 8216 |
| Artigos com seção na trilha | 5840 | 4527 |
| Artigos com subseção na trilha | 592 | 461 |
| Artigos com disposições na trilha | 2845 | 4046 |
| Banco | 84,8 MB | 103,2 MB |

Antes, o heading guardava só os dois últimos títulos encontrados, sem pilha: trilhas do tipo `CAPÍTULO II > CAPÍTULO III` (anterior + atual, sem nome). Agora é a pilha PARTE > LIVRO > TÍTULO > CAPÍTULO > SEÇÃO > SUBSEÇÃO, com o subtítulo descritivo da linha seguinte ao heading (ex.: `CAPÍTULO III DA AUSÊNCIA > Seção I Da Curadoria dos Bens do Ausente`). Parágrafo/inciso/alínea não são unidade citável neste acervo — a unidade é o artigo inteiro —, então a trilha termina no artigo; expandir para o artigo pai na API/web devolve esse texto completo, sem misturar com trilha/remissão.

## Remissões internas

Total **17389** menções em 6076 unidades; **15184 resolvidas**, 2205 marcadas não resolvidas (nunca chutadas).

| Tipo | Total | Resolvidas |
|---|---|---|
| anterior | 379 | 379 |
| expressa | 7215 | 5010 |
| interna | 9778 | 9778 |
| seguinte | 17 | 17 |

Motivos de não resolução: `destino_ambiguo` 3, `destino_ausente` 832, `outra_norma` 1370. `outra_norma` é remissão a norma diferente da dona do artigo (ex.: art. 5º da Constituição dentro de uma lei) — fora do escopo determinístico desta tarefa; `destino_ausente` é artigo citado que não existe como unidade no acervo; `destino_ambiguo` é artigo duplicado na norma.

## Variantes no dev

| Variante | MRR@10 | Recall@5 | Recall@10 | Cobertura | Prec. abst. | Rev. abst. | Ref. exata top-1 | Contexto dep. MRR | Ling. comum MRR | Lat. mediana (ms) | Lat. p95 (ms) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| a_base_c52 | 0,5732 | 0,7438 | 0,8562 | 0,6458 | 0,1765 | 0,375 | 1,0 | 0,5 | 0,4245 | 95,95 | 196,01 |
| b_trilha_c52 | 0,5906 | 0,7688 | 0,85 | 0,6875 | 0,1333 | 0,25 | 1,0 | 0,4722 | 0,4458 | 187,44 | 269,15 |
| c_trilha_remissoes_c52 | 0,5772 | 0,7438 | 0,85 | 0,6667 | 0,125 | 0,25 | 1,0 | 0,5 | 0,3384 | 172,26 | 248,47 |
| d_trilha_remissoes_peso2_c52 | 0,5634 | 0,7312 | 0,8 | 0,6667 | 0,125 | 0,25 | 1,0 | 0,4861 | 0,3542 | 102,6 | 262,92 |
| e_base_a52 | 0,5545 | 0,6188 | 0,7688 | 0,625 | 0,2222 | 0,5 | 1,0 | 0,4127 | 0,3947 | 15,53 | 71,32 |
| f_trilha_remissoes_a52 | 0,566 | 0,6875 | 0,7625 | 0,6667 | 0,1875 | 0,375 | 1,0 | 0,3819 | 0,3847 | 15,53 | 54,23 |

## Dev por categoria — a_base_c52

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

## Dev por categoria — c_trilha_remissoes_c52

| Categoria | n | MRR@10 | Recall@5 | Recall@10 | Cobertura | Prec. abst. | Rev. abst. |
|---|---|---|---|---|---|---|---|
| contexto_dependente | 6 | 0,5 | 0,6667 | 0,75 | 0,6667 | 0,0 | — |
| esfera_confundivel | 3 | 0,55 | 0,5 | 1,0 | 0,6667 | 0,0 | 0,0 |
| linguagem_comum | 12 | 0,3384 | 0,7083 | 0,7917 | 0,4167 | 0,0 | — |
| norma_ausente | 7 | — | — | — | 0,7143 | 1,0 | 0,2857 |
| ocr_ruidoso | 2 | 1,0 | 1,0 | 1,0 | 0,0 | 0,0 | — |
| referencia_exata | 7 | 1,0 | 1,0 | 1,0 | 1,0 | — | — |
| sinonimo_juridico | 7 | 0,5373 | 0,8571 | 0,9286 | 1,0 | — | — |
| vigencia | 4 | 0,5417 | 0,3125 | 0,625 | 0,5 | 0,0 | — |

## Decisão

Regra definida antes de medir: contexto só entra se, no dev, MRR geral ≥ base C52, contexto_dependente melhora e linguagem_comum e referência exata top-1 não caem.

**Decisão: contexto NÃO entra no padrão.** A melhor candidata (c_trilha_remissoes_c52) não passou na regra definida antes de medir; a trilha sozinha (b_trilha_c52, MRR dev 0,5906 contra 0,5732 da base, linguagem comum 0,4458 contra 0,4245) fica, porque já entra pela coluna heading com peso da 5.2; o contexto de remissões fica atrás de flag desligada na busca e disponível na API/web — resultado negativo registrado para o contexto.

contexto_dependente MRR dev: base 0,5 → candidata 0,5; linguagem_comum MRR: 0,4245 → 0,3384.

## Teste congelado (medido uma vez, sem ajuste)

| Variante | MRR@10 | Recall@5 | Recall@10 | Cobertura | Prec. abst. | Rev. abst. | Ref. exata top-1 |
|---|---|---|---|---|---|---|---|
| a_base_c52 | 0,4209 | 0,5625 | 0,6333 | 0,5417 | 0,2727 | 0,75 | 0,8571 |
| c_trilha_remissoes_c52 | 0,4386 | 0,5625 | 0,6333 | 0,4792 | 0,24 | 0,75 | 0,8571 |

Determinismo: candidata no dev medida duas vezes, idêntica (latência varia). Memória máxima do processo: 1311,1 MB. x86_64, 4 CPUs lógicas, Python 3.12.3.

## Interface

`GET /api/unidade/{id}` devolve `trilha` (lista), `artigo_pai` (texto completo do artigo, campo próprio) e `remissoes` (resolvidas com destino e marcadas com motivo). A página web da unidade mostra a trilha, lista as remissões com link para o destino resolvido e marca as não resolvidas. Nada disso mistura texto oficial com contexto.

## Como reproduzir

```bash
cp data/justino-fase5.db data/justino-fase5-antes54.db
.venv/bin/python scripts/ingerir_acervo_novo.py --db data/justino-fase5.db
FASTEMBED_CACHE_PATH=data/cache/fastembed \
    .venv/bin/python scripts/comparar_fase5_5_4.py --md docs/phase5-5.4-trilha.md
```
