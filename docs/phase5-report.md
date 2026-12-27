# Fase 5 · Relatório final

Data: 26 de dezembro de 2026. **Revisão jurídica: pendente** em tudo que segue.
Plano: `docs/phase5-plan.md`. Sem fine-tuning nesta fase, como o plano mandava:
mexeu-se em como o Justino procura, ordena, verifica e se abstém. Só trechos
continua o padrão do produto; resposta escrita segue desligada por padrão.

## As três perguntas do plano, respondidas com medição

1. **A busca entende linguagem comum?** Não entendia; melhorou muito e ainda não
   é boa o bastante. No conjunto novo de paráfrases (96 itens, sobreposição lexical
   da linguagem comum 0,11 contra 0,61 das perguntas antigas), a busca lexical
   achava o trecho certo no top-10 em **8%** dos casos de linguagem comum e
   abstinha em 87,5%. Depois de 5.2+5.3+5.4: Recall@10 de linguagem comum
   **0,833 no dev** e MRR geral dev **0,5906** (baseline remedida 0,2821).
   No teste congelado o ganho foi parcial: Recall@10 0,475→0,6333, MRR
   0,2505→0,4209 no combinado 5.2 e 0,4209 na híbrida — generaliza, menos que no dev.
2. **Melhorou sem perder referência exata?** Sim, melhorou junto: acerto top-1 de
   referência exata saiu de 0,2857 (geral, 5.1) para **1,0 no dev** e 0,8571 no
   teste congelado, com roteamento de referência ("art. 121 do Código Penal"
   deixou de perder para artigo 121 de outras leis).
3. **Vigência ampliada sem atualização automática?** Sim: **78 das 86 normas**
   federais confirmadas por hash contra a Compilação Monovigente do normas.leg.br
   (fonte, hash e data registrados); 8 sem compilação atual na fonte continuam
   "não verificada"; 0 divergências; por dispositivo, 12.258 confirmadas,
   299 revogadas marcadas, 536 não verificadas. Divergência vira fila de revisão,
   nunca troca de texto sozinha.

## O que entrou, tarefa a tarefa

- **Baseline** (`phase5-baseline.md`): acervo novo de 86 normas ingerido
  (13.093 unidades, 22.213 trechos), relatório reproduzível, determinismo
  confirmado em 3 execuções. Alerta achado: pergunta de IPTU municipal respondida
  com Estatuto da Cidade em vez de abster.
- **5.1 Avaliação** (`phase5-5.1-avaliacao.md`): 96 paráfrases dev 48/teste 48
  congelado, 8 categorias. Revelou o buraco: linguagem comum MRR 0,026.
- **5.2 Pesos e sinônimos** (`phase5-5.2-busca.md`): pesos por campo, 54 sinônimos
  revisáveis com pares proibidos validados (prescrição≠decadência, furto≠roubo),
  roteamento de referência. Dev MRR 0,2821→0,5545; linguagem comum
  Recall@10 0,083→0,667.
- **5.3 Híbrida** (`phase5-5.3-hibrida.md`): RRF lexical×denso 3:1
  (`JUSTINO_RETRIEVAL=C52_minilm`, queda automática para só palavras) é o padrão
  recomendado; linguagem comum Recall@10 dev 0,667→0,833. Custo: latência
  mediana ~12→97 ms, matriz densa 32,5 MB, re-embed de 22.213 trechos em ~15 min.
- **5.4 Trilha e remissões** (`phase5-5.4-trilha.md`): artigos com trilha
  descritiva 1.781→11.815 de 13.007, texto oficial byte a byte igual;
  17.389 remissões, 15.184 resolvidas e 2.205 marcadas não resolvidas sem chute;
  API/web mostram trilha, artigo pai e remissões. Dev MRR 0,5732→0,5906.
- **5.5 Vigência** (`phase5-5.5-vigencia.md`): ver pergunta 3 acima.
- **5.6 OCR/ruído** (`phase5-5.6-ocr.md`): acervo novo quase sem OCR; fila de
  4 itens com a Lei do Cheque no topo; amostra contra a fonte oficial provou que
  **o ruído vem da própria fonte** (CER 0,0) — recoleta limpa não existe.
- **5.7 Verificador** (`phase5-5.7-verificador.md`): checagem determinística por
  frase atrás de flag desligada; 58/60 no conjunto de desenvolvimento de frases
  (sem holdout — teto otimista), precisão de remoção 1,0, revocação 0,95.

## O que foi descartado, e por quê (resultado negativo também é entrega)

- **Radicalização leve** (5.2): piorou geral e referência exata; fora do padrão.
- **Reranqueador** (5.3): o leve em inglês derrubou o MRR (0,5732→0,3317,
  linguagem comum 0,0); o multilíngue custa ~8 s/pergunta nesta máquina.
- **Contexto de remissões na busca** (5.4): não melhorou contexto_dependente e
  piorou linguagem comum; flag desligada, disponível na API/web.
- **Segundo motor de OCR** (5.6): não conserta ruído que nasce na fonte oficial;
  só faz sentido no acervo original municipal/estadual, fora deste clone.
- **Verificador no padrão** (5.7): sem holdout independente nem revisão jurídica,
  não liga para usuário.

## Limitações que continuam verdadeiras

- Revisão jurídica **não aconteceu**: paráfrases, sinônimos e frases de avaliação
  foram escritos por IA/autor do projeto. Nenhum número aqui é validação jurídica.
- O banco original (estadual, municipal, súmulas; 245 normas) está na máquina do
  dono, fora do clone: baseline completa, OCR de verdade e dedupe dos acervos
  dependem dele. Números da Fase 5 são do acervo federal novo e **não comparáveis**
  aos da Fase 2.
- Abstenção continua o ponto fraco dos dois lados: busca responde parte do que
  devia abster (revocação dev caiu na híbrida) e o modelo da rodada 3 também
  (16/30 na avaliação fixa de respostas). Limiar do Gate não foi reajustado.
- Vigência "confirmada" = texto confere com a compilação atual da fonte na data;
  compilação tem valor jurídico não oficial e revogação tácita não é detectada.
  Cruzamento com o Senado falhou neste ambiente (403) e não foi martelado.
- Latências medidas com máquina carregada: ordem de grandeza, não ranking fino.

## Próximos passos, em ordem de valor

1. **Banco original do dono**: juntar/deduplicar com o acervo federal novo,
   baseline completa, OCR municipal/estadual com a fila da 5.6.
2. **Revisão jurídica** dos conjuntos (paráfrases, sinônimos, frases) e holdout
   independente do verificador — pré-requisito para qualquer alegação de qualidade
   e para ligar resposta escrita.
3. **Calibrar abstenção** no dev (limiar do Gate) com a busca nova, medindo
   cobertura × erro entre respondidas.
4. **Rodada 4 de treino** mirando abstenção e citação (falhas da v3: 16/30),
   avaliada no conjunto fixo de 30 e, quando ligado, filtrada pelo verificador.
5. Ampliar o catálogo federal além das 86 rumo às 100 verificadas da meta da 5.5,
   por relevância para pessoa comum, não volume cego.
