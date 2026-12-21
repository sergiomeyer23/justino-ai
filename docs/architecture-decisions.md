# Decisões de arquitetura (Fases 2 e 3)

Formato: decisão, motivo, evidência medida, o que fica em aberto.

## Sobre as referências de engenharia

O pedido indicou quatro livros. **O que foi efetivamente consultado:** as páginas `SKILL.md` e `patterns.md` do resumo "huyen-ai-engineering" da biblioteca interna (resumo do *AI Engineering*, de Chip Huyen) e a linha do catálogo para "kleppmann-ddia" (*Designing Data-Intensive Applications*). **Não foram consultados** *Introduction to Information Retrieval* (Manning, Raghavan, Schütze) nem *Speech and Language Processing* (Jurafsky e Martin), nem os livros originais. As recomendações abaixo atribuídas a um livro vêm só desses resumos. O que sei de BM25, RRF e métricas de recuperação vem de conhecimento geral e **não é citado a nenhum dos quatro livros**. Nenhum resumo da biblioteca cobre RAG jurídico ou corpora jurídicos brasileiros.

## D1. SQLite com FTS5 como base (sem PostgreSQL, sem banco vetorial)
- Motivo: acervo pequeno (10.079 unidades, 16.065 trechos, 32 MB) cabe em memória; uma dependência a menos; reprodutível por um único arquivo.
- Evidência: A responde com p50 de 6 ms e 35 MB de RAM.
- Em aberto: concorrência de escrita, múltiplos usuários, acervo 100 vezes maior.

## D2. Unidade de recuperação = unidade citável (artigo, súmula, ementa)
- Motivo: a resposta precisa apontar norma e dispositivo. Trechos de até 700 caracteres são só para o índice; o resultado é sempre a unidade inteira.
- Motivo adicional: a avaliação por unidade é a que serve a quem precisa citar; também medimos por norma.
- Ligação com a biblioteca (huyen-ai-engineering, `patterns.md`): avaliar a busca separada da geração.

## D3. Baseline lexical primeiro; embeddings só se a avaliação mostrar ganho
- Regra seguida: "BM25 é baseline forte e barato; embedding só se a avaliação pedir" (huyen-ai-engineering).
- Resultado: A venceu no dataset principal; B e C só mostraram ganho em amostra pequena em linguagem leiga. Decisão: A como padrão; C_minilm como opção, pendente de avaliação melhor (ver `phase2-report.md`, seção 7).

## D4. Combinação por RRF
- Motivo: não precisa calibrar escalas de pontuação diferentes (BM25 x cosseno). Parâmetro c = 60 é o valor corrente na prática (de memória; não verificado numa fonte nesta sessão).
- Evidência: C MiniLM empata estatisticamente com A em MRR/R@10 no dataset principal.
- Em aberto: pesos e c não foram otimizados (para evitar ajuste ao próprio dataset pequeno).

## D5. Modelos de embedding leves e multilíngues
- MiniLM (384 d) e potion (256 d): cabem folgadamente em 7,5 GB. `multilingual-e5-large` e outros não foram executados por risco de memória.
- Em aberto: modelo maior (mpnet) e modelos jurídicos em português; não testados.

## D6. Resposta extrativa com abstenção
- Motivo: toda frase tem fonte por construção; sem provedor de modelo, sem custo e sem envio do acervo para fora.
- Abstenção por (a) portão estrutural (súmula ou lei inexistente no acervo) e (b) cobertura dos termos da pergunta na melhor unidade (limiar escolhido no `dev`).
- Limite: não substitui avaliação jurídica; ver holdout (10/12).

## D7. Metadados jurídicos como sinalizadores, não como regras de decisão
- O banco guarda esfera, nível hierárquico heurístico, súmula vinculante x comum, marcas de revogação/alteração e vigência não verificada.
- Esses campos aparecem como **avisos** na resposta. Nunca resolvem conflito entre normas.

## D8. Proveniência e reprodutibilidade
- Cada arquivo bruto tem SHA-256 na tabela `sources`; cada coleta oficial guarda URL, data e hash. Ingestão determinística (verificado). Ligação com a biblioteca (kleppmann-ddia, só pela linha do catálogo: dados confiáveis e rastreáveis).
- Limite: a leitura do capítulo não foi feita; nada além do princípio de guardar origem e hash é atribuído ao livro.

## D9. Interface de modelo de linguagem independente de provedor (Fase 3)
- Implementada em `src/justino/llm.py`: `generate(prompt) -> texto` com provedor trocável. Provedores: um falso (para testes) e `OllamaProvider`, que **recusa servidor fora do próprio computador**. O acervo nunca sai da máquina.
- O modelo é só uma etapa: a abstenção vem antes, a validação depois.

## D10. Presença e vigência em eixos separados
- `presenca` (integral, parcial) e `vigencia` (vigente confirmada, revogada, não verificada), com a classe exibida por precedência. Nada é "vigente" por estar no acervo.
- Vigência confirmada só com fonte oficial consultada (Senado, 20 normas), com data e URL.

## D11. Categorias de presença e abstenção antes do modelo
- Integral, parcial, apenas mencionada, ausente. Lei só citada por outra norma não é tratada como disponível.
- Uma referência com ano só casa com norma de ano desconhecido se a pergunta disse a esfera (corrige a confusão entre LC 139/2011 federal e LC 139 municipal).

## D12. Validador que falha fechado
- Resposta sem citação válida, com citação inexistente, referência sem suporte, eco da pergunta, ou que afirma vigência sobre evidência revogada, é descartada.
- Avisos de status são inseridos pelo código, não pelo modelo.
- O validador é salvaguarda de estrutura, **não** juiz de correção jurídica. Duas regras foram adicionadas depois de ler respostas do conjunto de teste; isso está declarado em `phase3-report.md`.

## D13. OCR sem correção automática
- Texto nativo primeiro; OCR só em páginas digitalizadas; confiança registrada; trechos duvidosos sinalizados para revisão. Nenhum modelo gerador reescreve texto jurídico.

## D14. Licença
- Apache 2.0 só para o código original (`LICENSE`, `NOTICE`). Acervo, conversas e personalidade ficam fora do repositório.

## D15. O que não foi decidido
Servidor e deploy (não autorizado); frontend; qual modelo de linguagem usar (nenhum avaliado serve com segurança); escolha final entre A e C (sem diferença significativa); atualização dos seis textos federais possivelmente desatualizados.
