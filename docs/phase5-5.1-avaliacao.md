# Fase 5 · Tarefa 5.1 — avaliação com paráfrases e casos negativos

Data da medição: 2026-12-26. Commit de partida: `2b1317f`. Plano: [`phase5-plan.md`](phase5-plan.md). Baseline: [`phase5-baseline.md`](phase5-baseline.md).

## Conjunto novo

`eval/dataset/fase5_parafrases.jsonl`: **96 itens** sobre o acervo federal novo (86 normas), separados das 100 perguntas antigas e das 30 de resposta. Divisão dev/teste congelada e versionada (metade de cada categoria em cada lado); o teste nunca é usado para ajustar peso, limiar ou modelo. **Revisão jurídica: pendente** — paráfrases escritas por IA a partir dos temas do mapa de dúvidas, sem copiar sintagmas do trecho alvo; unidades esperadas verificadas programaticamente no banco ingerido.

| Categoria | n | dev | teste | Sobreposição lexical média |
|---|---|---|---|---|
| contexto_dependente | 12 | 6 | 6 | 0,445 |
| esfera_confundivel | 6 | 3 | 3 | 0,4452 |
| linguagem_comum | 24 | 12 | 12 | 0,1124 |
| norma_ausente | 14 | 7 | 7 | — |
| ocr_ruidoso | 4 | 2 | 2 | 0,7952 |
| referencia_exata | 14 | 7 | 7 | 0,4905 |
| sinonimo_juridico | 14 | 7 | 7 | 0,6427 |
| vigencia | 8 | 4 | 4 | 0,2901 |

Sobreposição lexical (mesma régua nos dois conjuntos): perguntas antigas elegíveis neste acervo (n=29): **0,61**; categoria linguagem_comum nova: **0,1124**. O README cita 76% para as antigas com a régua original; aqui a comparação válida é régua contra régua.

Limitações de categoria neste acervo: esfera confundível e norma ausente testam abstenção diante de norma municipal/estadual/súmula ausente (não há essas esferas no acervo novo); OCR ruidoso tem só 4 itens porque o ruído real encontrado é a Lei do Cheque (só cabeçalho, 26.826 caracteres) e o `Art. l97` do Código Penal dentro do art. 196. Vigência mede recuperação do dispositivo marcado revogado/redação antiga; a vigência das 86 normas continua não verificada (tarefa 5.5).

## Resultado da busca lexical atual (baseline, sem ajuste)

Geral (n=96): **MRR@10 0,2718 · Recall@5 0,4062 · Recall@10 0,4781 · nDCG@10 0,3212** (métricas de ranking só nos itens com unidade esperada). Acerto de referência exata (top-1): **0,2857**. Abstenção: precisão 0,2273, revocação 0,625; cobertura 0,5417; erro entre respondidas 0,3696.

| Categoria | n | MRR@10 | Recall@5 | Recall@10 | nDCG@10 | Prec. abst. | Rev. abst. | Cobertura | Erro resp. |
|---|---|---|---|---|---|---|---|---|---|
| contexto_dependente | 12 | 0,2917 | 0,3333 | 0,4167 | 0,3236 | 0,0 | — | 0,5833 | 0,5714 |
| esfera_confundivel | 6 | 0,1125 | 0,5 | 0,5 | 0,2044 | 1,0 | 0,5 | 0,8333 | 0,5 |
| linguagem_comum | 24 | 0,026 | 0,0417 | 0,0833 | 0,0394 | 0,0 | — | 0,125 | 1,0 |
| norma_ausente | 14 | — | — | — | — | 1,0 | 0,6429 | 0,3571 | — |
| ocr_ruidoso | 4 | 1,0 | 1,0 | 1,0 | 1,0 | 0,0 | — | 0,25 | 0,0 |
| referencia_exata | 14 | 0,3906 | 0,5714 | 0,7143 | 0,4663 | 0,0 | — | 0,9286 | 0,3077 |
| sinonimo_juridico | 14 | 0,4274 | 0,7143 | 0,7143 | 0,4976 | 0,0 | — | 0,9286 | 0,2308 |
| vigencia | 8 | 0,2146 | 0,4375 | 0,6562 | 0,3194 | 0,0 | — | 0,625 | 0,2 |

| Divisão | n | MRR@10 | Recall@10 | Cobertura |
|---|---|---|---|---|
| dev | 48 | 0,2929 | 0,5062 | 0,5625 |
| teste | 48 | 0,2507 | 0,45 | 0,5208 |

## Onde a busca mais erra

- Sem unidade esperada/aceitável no top-10: **41** itens que deviam responder.
- Devia abster e respondeu: **6** de 16 casos negativos.
- Absteve sem dever: **34** itens.

- F5-002 (referencia_exata/teste): esperava BR-CF1988:art.5; top-3: BR-CF1988:art.62, BR-LC-101:art.32, BR-CF1988:art.103
- F5-004 (referencia_exata/teste): esperava BR-DL-2848:art.121; top-3: BR-LEI-5172:art.121, BR-DL-3689:art.121, BR-LEI-7210:art.121
- F5-010 (referencia_exata/teste): esperava BR-LEI-8742:art.20; top-3: BR-LEI-8742:art.39, BR-LEI-8742:art.20A, BR-LEI-8742:art.29
- F5-011 (referencia_exata/dev): esperava BR-LEI-9099:art.3; top-3: BR-LEI-9099:art.90A, BR-LEI-9099:art.47, BR-LEI-9099:art.15
- F5-015 (linguagem_comum/dev): esperava BR-LEI-8078:art.49; top-3: BR-LEI-8906:art.7, BR-CF1988:art.81, BR-LEI-9613:art.12A
- F5-016 (linguagem_comum/teste): esperava BR-LEI-8078:art.18; top-3: BR-LEI-8245:art.42, BR-LEI-10406:art.901, BR-LEI-9503:art.326C
- F5-017 (linguagem_comum/dev): esperava BR-LEI-8078:art.42; top-3: BR-DL-5452:art.227, BR-DL-5452:art.226, BR-DL-5452:art.465
- F5-018 (linguagem_comum/teste): esperava BR-LEI-8078:art.43; top-3: BR-LEI-10406:art.1535, BR-LEI-10406:art.844, BR-LEI-10406:art.457
- F5-019 (linguagem_comum/dev): esperava BR-DL-5452:art.477; top-3: BR-LEI-10406:art.495, BR-LEI-10406:art.939, BR-LEI-10406:art.377
- F5-020 (linguagem_comum/teste): esperava BR-DL-5452:art.71; top-3: BR-DL-5452:art.813, BR-DL-5452:art.59A, BR-LEI-7210:art.33
- F5-021 (linguagem_comum/dev): esperava BR-DL-5452:art.130; top-3: BR-DL-3689:art.801, BR-DL-5452:art.307, BR-LEI-8078:art.71
- F5-022 (linguagem_comum/teste): esperava BR-DL-5452:art.487; top-3: BR-LEI-9503:art.38, BR-LEI-8212:art.12, BR-LEI-8213:art.11
- F5-023 (linguagem_comum/dev): esperava BR-LEI-10406:art.186, BR-LEI-10406:art.927; top-3: BR-DL-3689:art.599, BR-LEI-4591:art.15, BR-LEI-13105:art.253
- F5-024 (linguagem_comum/teste): esperava BR-LEI-10406:art.1784; top-3: BR-LEI-14620:art.39, BR-LEI-14620:art.41, BR-LEI-14620:art.25
- F5-025 (linguagem_comum/dev): esperava BR-LEI-8245:art.9; top-3: BR-LEI-10406:art.1233, BR-LEI-10406:art.868, BR-LEI-10406:art.625
- F5-026 (linguagem_comum/teste): esperava BR-LEI-8245:art.22; top-3: BR-LEI-10406:art.1382, BR-LEI-10406:art.623, BR-LEI-10406:art.1435
- F5-027 (linguagem_comum/dev): esperava BR-LEI-11340:art.22; top-3: BR-LEI-6015:art.59, BR-DL-5452:art.732, BR-LEI-13105:art.830
- F5-028 (linguagem_comum/teste): esperava BR-LEI-13709:art.18; top-3: BR-LEI-9279:art.241, BR-LEI-14597:art.90, BR-LEI-9279:art.71
- F5-029 (linguagem_comum/dev): esperava BR-LEI-8213:art.59; top-3: BR-LEI-14597:art.91, BR-LEI-10406:art.517, BR-LEI-9503:art.261
- F5-030 (linguagem_comum/teste): esperava BR-LEI-8742:art.20; top-3: BR-LEI-8213:art.53, BR-LEI-10406:art.1637, BR-LEI-8213:art.70
- F5-031 (linguagem_comum/dev): esperava BR-LEI-9503:art.165; top-3: BR-LEI-13105:art.375, BR-LEI-10406:art.36, BR-LEI-9503:art.29
- F5-032 (linguagem_comum/teste): esperava BR-DL-2848:art.155; top-3: BR-LEI-9503:art.255, BR-LEI-9394:art.47, BR-LEI-9503:art.201
- F5-033 (linguagem_comum/dev): esperava BR-DL-2848:art.171; top-3: BR-LEI-10406:art.481, BR-LEI-10406:art.1438, BR-LEI-10406:art.1462
- F5-035 (linguagem_comum/dev): esperava BR-LEI-8080:art.7; top-3: BR-LEI-10406:art.1893, BR-LEI-10406:art.460, BR-LEI-8069:art.11A
- F5-036 (linguagem_comum/teste): esperava BR-LEI-9099:art.3, BR-LEI-9099:art.9; top-3: BR-LEI-14620:art.5, BR-LC-123:art.3, BR-LC-123:art.79E
- F5-038 (linguagem_comum/teste): esperava BR-LEI-7998:art.3; top-3: BR-LEI-10406:art.84, BR-LEI-10406:art.1384, BR-LEI-9782:art.40
- F5-044 (sinonimo_juridico/teste): esperava BR-LEI-13709:art.7; top-3: BR-LEI-13709:art.5, BR-LEI-13709:art.6, BR-LEI-13709:art.10
- F5-048 (sinonimo_juridico/teste): esperava BR-LEI-12527:art.10; top-3: BR-LEI-12527:art.41, BR-LEI-12527:art.3, BR-LEI-14597:art.13
- F5-051 (sinonimo_juridico/dev): esperava BR-LEI-11343:art.28, BR-LEI-11343:art.33; top-3: BR-LEI-11343:art.23B, BR-LEI-11343:art.22B, BR-LEI-11343:art.23A
- F5-052 (sinonimo_juridico/teste): esperava BR-LEI-9656:art.35C; top-3: BR-LEI-9656:art.12, BR-LEI-8080:art.19J, BR-LEI-8069:art.227C
- F5-068 (vigencia/teste): esperava BR-DL-5452:art.384; top-3: BR-DL-5452:art.71, BR-DL-5452:art.242, BR-DL-5452:art.815
- F5-069 (vigencia/dev): esperava BR-CF1988:art.226; top-3: BR-LEI-6515:art.20, BR-LEI-10406:art.25, BR-DL-2848:art.182
- F5-075 (contexto_dependente/dev): esperava BR-LEI-8078:art.18; top-3: BR-LEI-8078:art.12, BR-DL-5452:art.734, BR-LEI-10406:art.446
- F5-077 (contexto_dependente/dev): esperava BR-DL-5452:art.477; top-3: BR-DL-5452:art.146, BR-LEI-4591:art.41, BR-LEI-10406:art.602
- F5-078 (contexto_dependente/teste): esperava BR-LEI-10406:art.186, BR-LEI-10406:art.927; top-3: BR-LEI-10406:art.1947, BR-DL-3689:art.140, BR-LEI-13105:art.1026
- F5-082 (contexto_dependente/teste): esperava BR-LEI-8213:art.74; top-3: BR-LEI-8213:art.78, BR-LEI-8213:art.76, BR-LEI-8213:art.73H
- F5-083 (contexto_dependente/dev): esperava BR-LEI-9503:art.165; top-3: BR-LEI-9503:art.309, BR-LEI-9503:art.169, BR-LEI-9503:art.176
- F5-085 (contexto_dependente/dev): esperava BR-LEI-8742:art.20; top-3: BR-LEI-8742:art.26C, BR-LEI-8213:art.25, BR-LEI-14620:art.5
- F5-086 (contexto_dependente/teste): esperava BR-DL-5452:art.130; top-3: BR-CF1988:art.175A, BR-LEI-14133:art.121, BR-LEI-10406:art.27
- F5-089 (esfera_confundivel/dev): esperava BR-LEI-9503:art.24; top-3: BR-LEI-9503:art.326A, BR-LEI-9503:art.7, BR-CF1988:art.22
- F5-092 (esfera_confundivel/teste): esperava BR-CF1988:art.22; top-3: BR-LEI-9503:art.20, BR-LEI-9503:art.326A, BR-LEI-9503:art.7

Casos negativos respondidos (deviam abster): F5-053 (norma_ausente), F5-054 (norma_ausente), F5-057 (norma_ausente), F5-059 (norma_ausente), F5-065 (norma_ausente), F5-091 (esfera_confundivel).

Abstenções indevidas: F5-003 (referencia_exata), F5-015 (linguagem_comum), F5-016 (linguagem_comum), F5-017 (linguagem_comum), F5-018 (linguagem_comum), F5-019 (linguagem_comum), F5-021 (linguagem_comum), F5-022 (linguagem_comum), F5-023 (linguagem_comum), F5-025 (linguagem_comum), F5-026 (linguagem_comum), F5-027 (linguagem_comum), F5-028 (linguagem_comum), F5-029 (linguagem_comum), F5-030 (linguagem_comum), F5-031 (linguagem_comum), F5-032 (linguagem_comum), F5-033 (linguagem_comum), F5-034 (linguagem_comum), F5-036 (linguagem_comum), F5-037 (linguagem_comum), F5-038 (linguagem_comum), F5-052 (sinonimo_juridico), F5-067 (vigencia), F5-068 (vigencia), F5-072 (vigencia), F5-075 (contexto_dependente), F5-078 (contexto_dependente), F5-079 (contexto_dependente), F5-081 (contexto_dependente), F5-086 (contexto_dependente), F5-093 (ocr_ruidoso), F5-095 (ocr_ruidoso), F5-096 (ocr_ruidoso).

## Latência, memória e determinismo

- Busca lexical: mediana **8,613 ms**, p95 **97,14 ms** (96 perguntas x 5 repetições, k=10, Linux x86_64, Python 3.12.3).
- Memória máxima do processo: 53,0 MB (ru_maxrss).
- Medição repetida duas vezes no mesmo processo: idêntica (latência/memória variam).

## Como reproduzir

```bash
.venv/bin/python scripts/ingerir_acervo_novo.py \
    --dir data/supplementary/legislation/federal-normas-leg \
    --db data/justino-fase5.db
.venv/bin/python scripts/avaliar_fase5.py --md docs/phase5-5.1-avaliacao.md
```

Nenhum ajuste de peso, sinônimo ou limiar foi feito nesta tarefa; ela só cria a régua e mede a baseline nela. Ajustes das tarefas 5.2–5.4 usam só a divisão dev.
