# Fase 5 · Tarefa 5.6 — Fila inteligente de OCR

Gerado em 2026-12-26 por `scripts/fila_ocr_fase5.py` sobre `data/justino-fase5.db` (86 normas, 13093 unidades). Fila versionada em `config/fila_ocr.json`; amostra em `config/amostra_ocr_fase5.json`.

## O que a auditoria achou (e o que não achou)

O acervo federal novo é texto digital do normas.leg.br: **quase não há OCR nele**. O ruído real é pequeno e concentrado; detector sem achado reporta zero, sem inventar ruído.

| Detector | Peso | Unidades | Ocorrências | Normas |
|---|---:|---:|---:|---|
| marcador_conversao | 10 | 0 | 0 | — |
| caractere_substituicao | 10 | 0 | 0 | — |
| mojibake | 8 | 0 | 0 | — |
| controle | 8 | 0 | 0 | — |
| artigo_letra_no_numero | 10 | 1 | 1 | BR-DL-2848 (1) |
| digito_letra_misturado | 6 | 2 | 2 | BR-DL-2848 (1), BR-LEI-9472 (1) |
| artigo_espaco_ponto | 7 | 1 | 71 | BR-LEI-7357 (71) |
| aspas_duplicadas | 3 | 1 | 37 | BR-LEI-7357 (37) |
| hifen_quebra_linha | 2 | 1 | 1 | BR-DL-5452 (1) |
| espaco_antes_pontuacao | 1 | 831 | 1652 | BR-LEI-10741 (232), BR-DL-3689 (120), BR-LEI-7357 (71) |

- Números suspeitos (letra em prazo/valor/ano): **3**.
- Unidades grandes com proporção de palavras-função abaixo do limiar de suspeito do pipeline de OCR (0.18): **0**.
- Marcador `@@@` nos arquivos brutos: 1 arquivos (a linha de metadado já é removida na ingestão; no banco, zero).
- Normas sem nenhum artigo reconhecido: BR-LEI-7357.
- Espaço antes de pontuação é o achado mais comum e é cosmético (tabelas de valores): conta na auditoria, não entra na fila sozinho.

## Fila ordenada

Prioridade = ruído (peso × ocorrências com teto, +50 sem artigos, +5 unidade >20 mil chars) + 3×aparições no top-10 das 196 perguntas de avaliação (busca A52) + importância da norma + números/prazos/valores. Conta aberta por item no JSON.

| # | Unidade | Prioridade | Achados | Busca top-10 | Esperada |
|---:|---|---:|---|---:|---:|
| 1 | BR-LEI-7357:cab | 320.0 | artigo_espaco_ponto×71, aspas_duplicadas×37 | 10 | 3 |
| 2 | BR-DL-2848:art.196 | 49.25 | artigo_letra_no_numero×1, digito_letra_misturado×1 | 2 | 2 |
| 3 | BR-LEI-9472:art.210 | 16.0 | digito_letra_misturado×1 | 1 | 0 |
| 4 | BR-DL-5452:art.580 | 13.5 | hifen_quebra_linha×1 | 2 | 0 |

## Amostra conferida contra a fonte oficial

Coletada em 2026-12-26 do normas.leg.br (um pedido por vez, com pausa). CER = erro por caractere do texto armazenado contra o mesmo trecho na fonte atual.

| Unidade | Versão na fonte | CER | Distância/chars | Fonte tem o mesmo ruído |
|---|---|---:|---|---|
| BR-LEI-7357:cab | Publicação Original [Lei nº 7.357 de 02/09/1985]  [Diário Oficial da União  de 03/09/1985] (p. 12897, col. 1) | 0.0 | 0/645 | sim |
| BR-DL-2848:art.196 | Compilação Monovigente na CD [Decreto-Lei nº 2.848 de 07/12/1940]  | 0.0 | 0/226 | sim |
| BR-LEI-9472:art.210 | Compilação Monovigente na CD [Lei nº 9.472 de 16/07/1997]  | 0.0 | 0/50 | sim |

## Decisão sobre motor de OCR

Tesseract neste ambiente: não instalado. O pipeline existente (`src/justino/ocr.py`) já é Tesseract com confiança por palavra e nenhuma correção automática. A amostra acima mede o texto **armazenado** contra a fonte: onde a própria fonte oficial carrega o ruído, trocar de motor não conserta nada — o conserto é revisão com trilha ou segmentador que aceite a forma da fonte, decisão do item da fila, não troca automática. Segundo motor só faz sentido no acervo original municipal/estadual (OCR de verdade), que está fora deste clone: lá, a fila e os detectores deste módulo se aplicam iguais, e a decisão de motor exige a amostra transcrita daquelas páginas, que não temos aqui.

## Limitações

- O acervo original com OCR (municipal/estadual/súmulas) está na máquina do Sérgio, fora do clone: esta fila cobre só as 86 normas federais novas. Frequência em busca idem, só perguntas existentes.
- Nenhum texto foi corrigido nesta tarefa. Correção exige item aprovado e trilha completa (original, fonte/motor, data, revisor) via `justino.ruido.registrar_correcao`.
- Revisão jurídica continua pendente.
