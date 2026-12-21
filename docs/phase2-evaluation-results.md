# Fase 2: avaliação comparativa de recuperação (gerado por `eval/report.py`)

Perguntas: 100 (dev 30, teste 70). Só entram números medidos nesta execução.

## Todas as perguntas com resposta no acervo (nível de unidade citável)

| Sistema | P@1 | P@3 | P@5 | R@1 | R@3 | R@5 | R@10 | MRR@10 | nDCG@3 | nDCG@5 | nDCG@10 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A lexical (FTS5/BM25) | 0.589 | 0.267 | 0.176 | 0.567 | 0.761 | 0.822 | 0.883 | 0.705 | 0.689 | 0.716 | 0.738 |
| B semântica MiniLM-multilíngue | 0.433 | 0.181 | 0.124 | 0.411 | 0.517 | 0.572 | 0.694 | 0.511 | 0.481 | 0.506 | 0.546 |
| B semântica potion-multilíngue | 0.356 | 0.167 | 0.113 | 0.344 | 0.472 | 0.522 | 0.6 | 0.44 | 0.425 | 0.446 | 0.472 |
| C híbrida RRF (A+MiniLM) | 0.489 | 0.259 | 0.184 | 0.467 | 0.728 | 0.861 | 0.928 | 0.659 | 0.635 | 0.692 | 0.714 |
| C híbrida RRF (A+potion) | 0.522 | 0.241 | 0.16 | 0.494 | 0.683 | 0.744 | 0.811 | 0.627 | 0.608 | 0.634 | 0.658 |

## Somente conjunto de teste

| Sistema | P@1 | P@3 | P@5 | R@1 | R@3 | R@5 | R@10 | MRR@10 | nDCG@3 | nDCG@5 | nDCG@10 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A lexical (FTS5/BM25) | 0.603 | 0.275 | 0.178 | 0.571 | 0.77 | 0.825 | 0.873 | 0.717 | 0.699 | 0.723 | 0.74 |
| B semântica MiniLM-multilíngue | 0.46 | 0.18 | 0.124 | 0.437 | 0.516 | 0.571 | 0.675 | 0.527 | 0.49 | 0.515 | 0.55 |
| B semântica potion-multilíngue | 0.349 | 0.175 | 0.121 | 0.341 | 0.5 | 0.556 | 0.635 | 0.454 | 0.439 | 0.463 | 0.49 |
| C híbrida RRF (A+MiniLM) | 0.492 | 0.259 | 0.178 | 0.468 | 0.73 | 0.833 | 0.913 | 0.661 | 0.637 | 0.681 | 0.707 |
| C híbrida RRF (A+potion) | 0.556 | 0.254 | 0.165 | 0.524 | 0.714 | 0.77 | 0.825 | 0.664 | 0.642 | 0.665 | 0.685 |

## Nível de norma (acertou a lei/súmula, não necessariamente o artigo)

| Sistema | P@1 | P@3 | P@5 | R@1 | R@3 | R@5 | R@10 | MRR@10 | nDCG@3 | nDCG@5 | nDCG@10 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A lexical (FTS5/BM25) | 0.878 | 0.344 | 0.209 | 0.828 | 0.944 | 0.956 | 0.967 | 0.921 | 0.912 | 0.916 | 0.92 |
| B semântica MiniLM-multilíngue | 0.656 | 0.3 | 0.191 | 0.617 | 0.822 | 0.867 | 0.867 | 0.751 | 0.753 | 0.772 | 0.772 |
| B semântica potion-multilíngue | 0.589 | 0.293 | 0.187 | 0.561 | 0.811 | 0.856 | 0.894 | 0.713 | 0.716 | 0.735 | 0.749 |
| C híbrida RRF (A+MiniLM) | 0.789 | 0.337 | 0.213 | 0.739 | 0.928 | 0.978 | 0.978 | 0.875 | 0.867 | 0.889 | 0.889 |
| C híbrida RRF (A+potion) | 0.833 | 0.326 | 0.207 | 0.783 | 0.9 | 0.944 | 0.944 | 0.887 | 0.868 | 0.887 | 0.887 |

## Latência (ms por consulta, após aquecimento) e memória

| Sistema | p50 | p95 | média | RSS pico (MB) | carga (s) |
|---|---|---|---|---|---|
| A lexical (FTS5/BM25) | 6.1 | 22.7 | 9.6 | 35 | 0.07 |
| B semântica MiniLM-multilíngue | 19.5 | 29.0 | 19.9 | 686 | 1.29 |
| B semântica potion-multilíngue | 1.0 | 2.9 | 1.4 | 1296 | 2.6 |
| C híbrida RRF (A+MiniLM) | 49.2 | 108.1 | 56.3 | 687 | 1.34 |
| C híbrida RRF (A+potion) | 14.9 | 46.3 | 20.7 | 1296 | 2.69 |

## Por categoria (MRR@10 / R@10)

| Categoria (n) | A lexical (FTS5/BM25) | B semântica MiniLM-multilíngue | B semântica potion-multilíngue | C híbrida RRF (A+MiniLM) | C híbrida RRF (A+potion) |
|---|---|---|---|---|---|
| alteracoes_legislativas (8) | 0.812 / 1.0 | 0.325 / 0.438 | 0.228 / 0.438 | 0.744 / 0.938 | 0.618 / 0.938 |
| legislacao_estadual (12) | 0.725 / 1.0 | 0.642 / 0.917 | 0.665 / 0.917 | 0.764 / 1.0 | 0.778 / 0.917 |
| legislacao_federal (24) | 0.465 / 0.708 | 0.447 / 0.625 | 0.175 / 0.292 | 0.487 / 0.917 | 0.28 / 0.583 |
| legislacao_municipal (14) | 0.946 / 1.0 | 0.865 / 0.929 | 0.865 / 1.0 | 0.899 / 1.0 | 0.952 / 1.0 |
| multiplas_jurisdicoes (8) | 0.588 / 0.625 | 0.481 / 0.625 | 0.414 / 0.5 | 0.604 / 0.625 | 0.654 / 0.688 |
| premissa_incorreta (8) | 0.554 / 0.938 | 0.505 / 0.875 | 0.247 / 0.438 | 0.719 / 0.875 | 0.625 / 0.75 |
| sumulas_precedentes (16) | 0.919 / 1.0 | 0.313 / 0.5 | 0.513 / 0.688 | 0.583 / 1.0 | 0.74 / 0.938 |

## Abstenção (conjunto de teste; τ escolhido no dev)

| Sistema | τ | sem abstenção: perdidas / indevidas | cobertura: recall abst. / indevida | cobertura+portão: recall abst. / indevida |
|---|---|---|---|---|
| A lexical (FTS5/BM25) | 0.35 | 7 / 0 | 0.286 / 0.048 | 0.571 / 0.048 |
| B semântica MiniLM-multilíngue | 0.35 | 7 / 0 | 0.714 / 0.238 | 0.857 / 0.254 |
| B semântica potion-multilíngue | 0.2 | 7 / 0 | 0.286 / 0.079 | 0.714 / 0.095 |
| C híbrida RRF (A+MiniLM) | 0.55 | 7 / 0 | 0.714 / 0.254 | 0.857 / 0.254 |
| C híbrida RRF (A+potion) | 0.55 | 7 / 0 | 0.714 / 0.27 | 0.857 / 0.27 |

## Citações da resposta extrativa (teste, top-3)

| Sistema | respondidas | precisão da citação@3 | citação correta em top-3 | citações literais | alerta de cancelamento |
|---|---|---|---|---|---|
| A lexical (FTS5/BM25) | 60 | 0.283 | 0.833 | 180/180 | 2/2 |
| B semântica MiniLM-multilíngue | 47 | 0.234 | 0.702 | 141/141 | 2/2 |
| B semântica potion-multilíngue | 57 | 0.193 | 0.579 | 171/171 | 1/2 |
| C híbrida RRF (A+MiniLM) | 47 | 0.277 | 0.83 | 141/141 | 2/2 |
| C híbrida RRF (A+potion) | 46 | 0.29 | 0.87 | 138/138 | 1/1 |
