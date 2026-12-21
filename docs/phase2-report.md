# Fase 2: relatório comparativo de recuperação

Data da execução: 21/12/2026. Máquina: 8 CPUs, 7,5 GB de RAM, Python 3.12.3, sem GPU. Todos os números abaixo foram medidos nesta execução; as tabelas completas estão em [`phase2-evaluation-results.md`](phase2-evaluation-results.md) (gerado por `eval/report.py`) e os brutos em `eval/results/`.

## 1. Resumo

- **Nenhuma abordagem venceu em tudo.** No dataset principal (100 perguntas), a busca lexical (A) foi a melhor. Num conjunto pequeno em linguagem leiga (20 perguntas), a semântica com MiniLM (B) e a híbrida com MiniLM (C) ficaram à frente de A, mas todas com desempenho baixo.
- **Decisão provisória:** manter A (FTS5/BM25) como padrão. Embeddings **não** estão justificados como padrão com a evidência atual. A híbrida RRF com MiniLM fica como opção ligável, para ser decidida com perguntas escritas por usuários reais ou por advogado (ver seção 7).
- **O dataset principal tem viés a favor da busca lexical** (medido, seção 5): as perguntas foram escritas olhando o texto da lei e repetem 76% dos termos da unidade-alvo; perguntas leigas repetem só 30%.
- Abstenção funciona melhor para citar número inexistente (súmula/lei) do que para tema ausente sem número. Resposta jurídica **não foi avaliada por jurista**: tudo que depende disso está marcado como pendente.

## 2. Sistemas comparados

| Sigla | O que é | Observação |
|---|---|---|
| A | FTS5 + BM25 (`unicode61`, sem acentos), termos da pergunta ligados por OR, sem stopwords | índice de trechos ≤ 700 caracteres, prefixado com o título da norma e o rótulo da unidade |
| B_minilm | cosseno em força bruta (numpy) sobre `paraphrase-multilingual-MiniLM-L12-v2` (384 dimensões, ONNX/fastembed) | o modelo lê no máximo 128 tokens; trechos maiores são truncados |
| B_potion | idem, com `potion-multilingual-128M` (256 dimensões) | |
| C_* | RRF (c = 60, profundidade 50) de A com B | pesos iguais; pesos **não** foram testados |

Resultado de recuperação é medido por **unidade citável** (artigo, súmula, ementa). Trechos da mesma unidade são fundidos antes de medir.

## 3. Dataset principal (automático)

100 perguntas: 14 municipais, 12 estaduais, 24 federais, 16 súmulas/precedentes, 8 multijurisdição, 10 sem resposta no acervo, 8 com premissa incorreta, 8 sobre alteração legislativa. Divisão: 30 `dev` e 70 `test`. Cada referência esperada foi conferida por programa contra o texto do acervo (`eval/verify_dataset.py`, 0 falhas). **Isso confirma que o trecho existe e contém a frase, não que o jurista concordaria com a escolha.** As 100 perguntas têm `revisao_juridica_humana: pendente`.

Métricas sobre as 90 perguntas com resposta no acervo (todas as divisões):

| Sistema | P@1 | R@5 | R@10 | MRR@10 | nDCG@10 |
|---|---|---|---|---|---|
| A lexical | 0,589 | 0,822 | 0,883 | **0,705** | **0,738** |
| B MiniLM | 0,433 | 0,572 | 0,694 | 0,511 | 0,546 |
| B potion | 0,356 | 0,522 | 0,600 | 0,440 | 0,472 |
| C A+MiniLM | 0,489 | 0,861 | **0,928** | 0,659 | 0,714 |
| C A+potion | 0,522 | 0,744 | 0,811 | 0,627 | 0,658 |

Só no conjunto `test` (70 perguntas, 63 com resposta) a ordem se mantém (A: MRR 0,717; C MiniLM: 0,661; C potion: 0,664).

**Diferença contra A, IC 95% por bootstrap pareado** (90 perguntas, 10.000 reamostragens, semente fixa; `eval/bootstrap.py`):

| Sistema | Δ MRR@10 | Δ R@10 |
|---|---|---|
| B MiniLM | −0,193 [−0,296; −0,091] | −0,189 [−0,294; −0,089] |
| B potion | −0,265 [−0,349; −0,179] | −0,283 [−0,383; −0,194] |
| C MiniLM | −0,046 [−0,117; +0,027] | +0,044 [−0,011; +0,106] |
| C potion | −0,078 [−0,143; −0,016] | −0,072 [−0,139; −0,011] |

Leitura: B é pior que A com folga estatística; C com MiniLM **não se distingue** de A (o intervalo inclui zero), com leve sinal de mais revocação em 10 e menos precisão na primeira posição.

Por categoria, A vai bem em súmulas (MRR 0,919) e municipal (0,946) e mal em federal (0,465), onde C MiniLM tem R@10 de 0,917 contra 0,708 de A. Categorias têm de 8 a 24 perguntas: serve para levantar hipótese, não para concluir.

No nível da **norma** (acertou a lei ou súmula certa, não necessariamente o artigo) A tem MRR 0,921 e R@10 0,967.

## 4. Custo (medido)

| Sistema | latência p50 / p95 (ms) | RAM de pico (MB) | carga (s) |
|---|---|---|---|
| A | 6,1 / 22,7 | 35 | 0,07 |
| B MiniLM | 19,5 / 29,0 | 686 | 1,3 |
| B potion | 1,0 / 2,9 | 1.296 | 2,6 |
| C A+MiniLM | 49,2 / 108,1 | 687 | 1,3 |
| C A+potion | 14,9 / 46,3 | 1.296 | 2,7 |

Geração dos vetores (única vez, 16.065 trechos): MiniLM 568 s (28 trechos/s) com pico de 766 MB; potion 2 s de cálculo (o pico de 1.206 MB inclui o carregamento do modelo, que levou 76 s na primeira vez por causa do download). Matrizes: 23,5 MB e 15,7 MB. A latência foi medida em máquina parada; é de uma máquina só e não representa servidor.

## 5. Dois conjuntos extras, escritos depois (valor limitado, leia as ressalvas)

**5.1 Holdout de abstenção.** Depois de congelar o sistema (A + portão estrutural + limiar de cobertura 0,35 escolhido no `dev`), escrevi 12 perguntas sobre normas ausentes do acervo e 6 controles com resposta. Rodou **uma vez** (`eval/run_holdout.py` recusa repetir).

| Tipo | Abstenção correta |
|---|---|
| Lei federal ausente, com número (4) | 3/4 |
| Súmula inexistente no acervo (3) | 3/3 |
| Lei municipal ausente, com número (1) | 0/1 |
| Norma ausente, sem número (4) | 4/4 |
| **Total** | **10/12** |
| Controles com resposta que o sistema recusou | 0/6 |

As duas falhas são do portão estrutural, não de busca: (a) a Lei 14.133/2021 é citada dentro do Código Penal, então "consta nos trechos próximos" e o portão deixou passar; (b) "Lei Municipal de Cascavel 7.919" não casou com a expressão regular por causa do "de Cascavel" no meio. **Não corrigi isso e rodei de novo no holdout**, para não ajustar ao próprio teste; a correção entra como trabalho futuro.

Ressalvas: as perguntas foram escritas por mim, 12 casos são pouco, e as regras do portão foram desenhadas depois de ver o dataset principal.

**5.2 Controles e conjunto em linguagem leiga.** Os 6 controles do holdout, escritos em linguagem natural, mostraram algo que o dataset principal não mostrava: com A só 2 das 6 referências ficaram nos 3 primeiros resultados. Isso levou a medir a sobreposição de termos entre pergunta e unidade-alvo (cobertura por radicais de 5 letras):

| Conjunto | n | cobertura média |
|---|---|---|
| Dataset principal | 90 | 0,76 |
| Controles do holdout | 6 | 0,55 |
| Conjunto leigo (abaixo) | 20 | 0,30 |

Escrevi então 20 perguntas em linguagem de leigo, com referência conferida por programa (`eval/holdout/questions_leigos.jsonl`; só federal e súmulas, **sem municipal**). Rodado uma vez em todos os sistemas:

| Sistema | P@1 | R@3 | R@10 | MRR@10 | nDCG@10 |
|---|---|---|---|---|---|
| A | 0,05 | 0,10 | 0,30 | 0,112 | 0,156 |
| B MiniLM | 0,15 | 0,35 | 0,40 | 0,243 | 0,282 |
| B potion | 0,10 | 0,25 | 0,30 | 0,179 | 0,210 |
| C A+MiniLM | 0,20 | 0,30 | 0,40 | **0,265** | **0,297** |
| C A+potion | 0,05 | 0,05 | 0,30 | 0,100 | 0,146 |

Ressalvas: n = 20, sem intervalo de confiança calculado; escrito por mim depois de ver a falha, então não é independente; cada pergunta tem **uma** unidade-alvo, mas várias podem ser respostas válidas (isso reduz todos os números); o índice atual usa só o número da lei no prefixo (por exemplo "Lei nº 8.078"), sem o nome popular ("Código de Defesa do Consumidor"), o que prejudica A e B.

## 6. Respostas e citações (extrativas)

O módulo de resposta devolve **trechos literais** com norma, rótulo, avisos e aviso de que não é parecer. Resultados no `test` (63 perguntas com resposta, τ do `dev`):

- as citações exibidas coincidem 100% com o texto do banco (porque são cópias);
- **citação correta entre as 3 primeiras:** A 0,833; C MiniLM 0,830; C potion 0,870; B MiniLM 0,702; B potion 0,579. Precisão da citação@3: de 0,19 a 0,29 (há só 1 a 2 unidades-alvo e 3 citações);
- alerta de súmula cancelada: 2/2 com A (só 2 casos no teste).

**Fidelidade e "afirmações sem fundamento" são zero por construção** (a resposta é cópia). Isso **não mede qualidade jurídica** e **não deve ser apresentado como resultado**. Avaliar um modelo de linguagem que gere texto exige um modelo e revisão humana: **não avaliado**.

## 7. O que a evidência permite e não permite

Permite:
1. A busca lexical é um baseline forte aqui: nenhum sistema semântico a superou no dataset principal.
2. B sozinha (sem lexical) piora com folga estatística.
3. A abstenção por número inexistente funciona; abstenção por tema ausente só foi testada em 4 perguntas do holdout.

Não permite:
1. Afirmar que embeddings "não servem": em linguagem leiga, MiniLM ajudou, em amostra de 20.
2. Escolher pesos do RRF, modelo maior (mpnet, e5), ou tamanho de trecho: não testados.
3. Dizer que as respostas estão juridicamente corretas: nenhuma revisão por jurista foi feita.

Próximos experimentos, em ordem de custo/benefício (não executados):
1. Prefixo do índice com o nome popular da norma e a referência estrutural de súmula/artigo (variante D); medir de novo.
2. Conjunto de perguntas reais, escritas por quem consulta (ou por advogado), com divisão `dev`/`test` antes de olhar os resultados.
3. Pesos do RRF e modelos maiores, só se o item 2 mostrar espaço.
4. Corrigir o portão (itens da seção 5.1) e medir num novo holdout.

## 8. Quem avalia o quê

| Avaliação | Como foi feita | Precisa de revisão humana? |
|---|---|---|
| P@K, R@K, MRR, nDCG@K (unidade e norma) | automática, contra as referências do dataset | **Sim, nas referências**: advogado deve confirmar que a unidade-alvo é a resposta correta |
| Citação correta e literal | automática | Sim, mesma razão |
| Abstenção | automática, contra o comportamento esperado do dataset | Sim: decidir se "sem resposta no acervo" é juridicamente certo |
| Alerta de cancelamento/alteração | automática (sinalizador das fontes) | Sim: o sinalizador reflete a marca do texto, não análise de vigência |
| Latência e memória | automática (uma máquina) | Não |
| Correção jurídica da resposta, interpretação, hierarquia e competência em caso real | **não avaliada** | **Obrigatória** |
| Fidelidade e afirmações sem fundamento de texto gerado por modelo | **não avaliada** (não há geração) | **Obrigatória** |
