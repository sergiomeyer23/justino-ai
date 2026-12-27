# Justino AI · Fase 5 · Plano de execução

Data da proposta: 26 de dezembro de 2026
Status: concluída em 26/12/2026 — baseline e tarefas 5.1 a 5.7 feitas (ver phase5-baseline.md, phase5-5.1-avaliacao.md, phase5-5.2-busca.md, phase5-5.3-hibrida.md, phase5-5.4-trilha.md, phase5-5.5-vigencia.md, phase5-5.6-ocr.md e phase5-5.7-verificador.md); relatório final em phase5-report.md

## 1. Objetivo

Responder, com medição confiável, a três perguntas:

1. A busca entende perguntas em linguagem comum, sem repetir as palavras da lei?
2. Dá para melhorar essa busca sem perder a precisão em referência exata, como lei e artigo citados diretamente?
3. Dá para ampliar a confirmação de vigência sem atualizar o acervo automaticamente e sem revisão?

A Fase 5 não tem como objetivo deixar a resposta mais fluente. O modo só trechos continua sendo o padrão.

## 2. Precisa treinar a IA de novo?

Não. Nenhuma tarefa obrigatória desta fase exige fine-tuning do modelo de linguagem nem treinamento de um modelo novo.

É importante separar quatro coisas que costumam ser chamadas de treinamento:

| Operação | O que é | Entra na Fase 5? |
| --- | --- | --- |
| Fine-tuning de LLM | Alterar os pesos do modelo de linguagem com exemplos | Não |
| Fine-tuning de embeddings | Alterar os pesos do modelo que transforma texto em vetor | Não |
| Reindexação | Recalcular índice de palavras, vetores ou trilhas a partir do mesmo acervo | Sim |
| Calibração | Ajustar poucos números, como pesos de campo, peso da fusão e limiar de abstenção | Sim |
| Regra e dicionário | Parser de referência, sinônimos controlados, roteamento de consulta | Sim |

Consequências práticas:

- Mudar peso de campo no FTS5 exige reindexar ou apenas mudar a consulta, conforme a implementação atual. Não treina nada.
- Adicionar trilha hierárquica ao texto indexado exige reindexar os trechos. O texto oficial exibido não muda.
- Trocar o modelo de embeddings, se isso for testado, exige gerar os vetores dos 16.299 trechos outra vez. Isso é inferência em lote e reindexação, não treinamento.
- Usar um reranqueador pronto é só inferência sobre os melhores candidatos. Não treina nada.
- Ajustar peso do RRF e limiar de abstenção usa o conjunto de desenvolvimento. São poucos parâmetros e o ajuste é barato e repetível.
- Se um dia houver fine-tuning de embeddings ou do LLM, isso será uma fase separada, com dataset próprio. Não é pré-requisito aqui e não é recomendado agora, porque o conjunto de avaliação ainda é pequeno e sem revisão jurídica independente.

Resumo para não confundir: a Fase 5 mexe em como o Justino procura, ordena, verifica e se abstém. Ela não ensina direito novo para um modelo. A fonte continua sendo o acervo.

## 3. Princípios

- Sem fine-tuning obrigatório.
- Sem dependência obrigatória de serviço externo.
- Só trechos como padrão. Resposta escrita, se testada, fica atrás de flag desligada.
- Conjunto de teste congelado. Ajuste só no conjunto de desenvolvimento.
- Toda mudança de busca entra isolada e comparada com a baseline.
- Medir qualidade, latência e memória juntos. Ganho que não cabe na máquina não é ganho.
- Nenhuma atualização automática de texto normativo. Divergência de fonte vira fila de revisão.
- Nenhum percentual de confiança exibido sem calibração no conjunto novo.
- Mudanças reversíveis por flag ou por reconstrução do índice.

## 4. Baseline antes de mexer

Antes de qualquer tarefa, registrar:

- Commit atual.
- Versão e hash do acervo e do índice.
- Número de normas, unidades citáveis e trechos.
- Métricas atuais nas 90 perguntas existentes.
- Latência mediana e p95 da busca na máquina de referência.
- Memória usada com busca por palavras, busca semântica e modo híbrido.
- Comportamento atual de abstenção nas perguntas de norma ausente.

Critério de aceite:

- Existe um relatório curto de baseline reproduzível por comando documentado.
- Rodar a avaliação duas vezes produz o mesmo resultado, salvo variação de latência.

## 5. Tarefa 5.1 · Avaliação com paráfrases e casos negativos

### O que fazer

Criar um conjunto novo, separado das 90 perguntas atuais, com divisão entre desenvolvimento e teste congelado.

Categorias mínimas:

- Referência exata: lei, artigo, parágrafo ou súmula citados diretamente.
- Linguagem comum: problema descrito sem o termo técnico da norma.
- Sinônimo jurídico: termo próximo, mas não idêntico ao texto legal.
- Norma ausente: pergunta plausível sobre algo fora do acervo.
- Vigência: dispositivo revogado, alterado ou com redação antiga.
- Contexto dependente: resposta exige artigo e parágrafo, exceção ou remissão a outro dispositivo.
- Esfera confundível: temas parecidos nas esferas federal, estadual e municipal.
- OCR ruidoso: resposta em documento com marcador de ruído.

Campos mínimos por item:

- Identificador.
- Pergunta.
- Categoria.
- Esfera esperada.
- Unidades citáveis esperadas.
- Unidades aceitáveis, quando houver mais de uma resposta defensável.
- Unidades proibidas, por exemplo redação revogada.
- Deve se abster: sim ou não.
- Justificativa curta da resposta esperada.
- Autor da pergunta.
- Revisor, quando houver.
- Divisão: desenvolvimento ou teste.

Cuidados:

- Quem escreve a paráfrase não deve copiar sintagmas longos do trecho alvo.
- Medir a sobreposição de palavras entre pergunta e trecho esperado e registrar essa métrica por categoria.
- Se uma IA ajudar a sugerir paráfrases, um humano reescreve e confere. Paráfrase gerada a partir do trecho tende a repetir o vocabulário dele.
- Não usar o conjunto de teste para escolher peso, limiar ou modelo.

Métricas:

- MRR@10.
- Recall@5 e Recall@10.
- nDCG@10, quando houver relevância graduada.
- Acerto de referência exata.
- Precisão e revocação da abstenção.
- Cobertura: fração de perguntas respondidas.
- Erro entre as respondidas.
- Latência mediana e p95.
- Memória máxima durante a busca.

Critérios de aceite:

- Cada categoria tem itens suficientes para leitura separada, e não só média geral.
- A categoria de linguagem comum tem sobreposição lexical visivelmente menor que as 90 perguntas atuais.
- Existe pelo menos um bloco de normas ausentes e um bloco de vigência.
- O conjunto de teste está congelado e versionado.
- O relatório mostra resultado por categoria, não apenas média.

## 6. Tarefa 5.2 · FTS5 com pesos por campo e consulta tratada

### O que fazer

Testar, uma mudança por vez:

1. Pesos por campo no BM25 do FTS5, com ementa, título da norma e títulos de capítulo ou seção valendo mais que o corpo do trecho.
2. Normalização de acentos na indexação e na consulta.
3. Cópia indexável tratada para português, com radicalização leve e sinônimos jurídicos controlados. O texto oficial exibido permanece intacto.
4. Roteamento de consulta:
   - Referência exata vai para parser de referência e busca lexical.
   - Pergunta em linguagem comum vai para busca híbrida.
   - Consulta ambígua mantém comportamento conservador e pode se abster.

Cuidado com sinônimos: expansão errada mistura institutos diferentes. Prescrição e decadência, por exemplo, não são sinônimos e não devem ser expandidos um pelo outro. Todo par de sinônimos precisa de justificativa e teste que mostre que ele não piora outra categoria.

Critérios de aceite:

- Cada mudança tem comparação isolada contra a baseline no conjunto de desenvolvimento.
- Referência exata não piora de forma relevante.
- Linguagem comum ou sinônimo jurídico melhora, ou a mudança é descartada e o resultado negativo é registrado.
- Sinônimos ficam em arquivo revisável, não escondidos no código.

Treinamento: nenhum. Pode exigir reindexação da cópia tratada.

## 7. Tarefa 5.3 · RRF e reranqueamento leve

### O que fazer

Comparar, no conjunto de desenvolvimento:

- Só palavras.
- Só semântica com o modelo atual.
- Híbrida atual.
- Híbrida com RRF e pesos diferentes para lexical e denso.
- RRF mais reranqueador leve sobre os 30 a 50 melhores candidatos, atrás de flag.
- Opcional: um modelo de embeddings alternativo e leve, apenas se couber na máquina com folga.

Registrar para cada variante: qualidade por categoria, latência, memória, tamanho do índice e tempo de reindexação.

Critérios de aceite:

- A variante escolhida melhora linguagem comum sem derrubar referência exata.
- O reranqueador só entra se o ganho justificar latência e memória medidas.
- Se trocar embeddings, o tempo de gerar vetores do acervo inteiro está medido e documentado.
- Existe caminho de volta para só palavras se o componente denso falhar.

Treinamento: nenhum. Trocar embeddings exige re-embeddar o acervo. Reranqueador pronto é inferência.

## 8. Tarefa 5.4 · Trilha hierárquica e referências cruzadas

### O que fazer

Auditar se cada trecho indexado carrega a trilha completa:

- Norma.
- Livro, título, capítulo e seção, quando existirem.
- Artigo.
- Parágrafo, inciso e alínea, quando forem a unidade citável.

Adicionar essa trilha ao texto usado para busca, sem alterar o texto oficial exibido.

Resolver remissões internas frequentes no índice, por exemplo:

- Artigo anterior e parágrafo anterior.
- Remissão expressa a outro artigo da mesma norma.
- Definição remetida a outro dispositivo, quando a resolução for determinística.

Permitir expandir da unidade citável para o artigo pai na interface, sem misturar os textos.

Critérios de aceite:

- Teste de exibição garante que o trecho oficial continua byte a byte igual ao armazenado.
- Perguntas de contexto dependente melhoram ou o resultado negativo é registrado.
- Remissão não resolvida com segurança fica marcada como não resolvida, nunca chutada.

Treinamento: nenhum. Exige reindexação.

## 9. Tarefa 5.5 · Vigência versionada por dispositivo

### O que fazer

Piloto federal: sair das 20 normas com vigência confirmada para uma meta de 100 normas federais verificadas, sem prometer cobertura total.

Fontes para cruzar:

- Novo Portal da Legislação da Presidência, com metadados estruturados e atualização incremental.
- Dados abertos legislativos do Congresso e texto artigo por artigo em normas.leg.br, usando a URN LexML como identificador quando disponível.
- Fonte oficial já usada pelo acervo, como conferência.

Modelo mínimo por dispositivo:

- Identificador da unidade citável.
- URN LexML da norma, quando houver.
- Versão do texto.
- Início de vigência conhecido.
- Fim de vigência conhecido, quando houver.
- Ato que alterou.
- Ato que revogou, quando houver.
- Fonte consultada.
- Hash do texto conferido.
- Data da última verificação.
- Estado: confirmada, não verificada, divergência aguardando revisão ou revogada.

Job de verificação:

- Compara hash e metadados com a fonte.
- Não altera texto normativo sozinho.
- Cria item de revisão quando algo muda.
- Registra fonte que falhou, sem marcar como verificada.

Interface:

- Selo de vigência só aparece quando houver verificação registrada.
- Norma sem verificação continua dizendo que a vigência não foi confirmada.
- Divergência aguardando revisão não é exibida como texto novo.

Critérios de aceite:

- Cobertura de vigência é relatada por esfera e por estado.
- Nenhuma norma muda de texto sem item de revisão aprovado.
- Revogação expressa conhecida impede tratar a redação antiga como vigente.
- Limitação sobre revogação tácita e interpretação continua escrita nas limitações.

Treinamento: nenhum. É coleta, cruzamento de fontes, versionamento e fila de revisão.

## 10. Tarefa 5.6 · Fila inteligente de OCR

### O que fazer

Priorizar os documentos com ruído de OCR por:

- Baixa confiança do OCR.
- Frequência de aparição nos resultados de busca.
- Importância da norma no acervo.
- Presença de números, prazos e valores, onde erro de OCR é mais perigoso.

Antes de trocar de motor, transcrever manualmente uma amostra pequena de páginas e medir erro por caractere do motor atual. Só então testar um segundo motor nas páginas ruins. Discordância entre motores vira sinal de revisão humana.

Critérios de aceite:

- Existe fila ordenada dos documentos que pedem revisão.
- A decisão de trocar ou não de motor é baseada na amostra transcrita, não em impressão.
- Texto corrigido mantém trilha de origem: OCR original, motor, data e revisor quando houver.

Treinamento: nenhum. Segundo motor é inferência. Correção humana é revisão de dado.

## 11. Tarefa 5.7 · Verificador de afirmações, experimental

### O que fazer

Manter só trechos como padrão. Atrás de flag desligada, testar um verificador para resposta escrita:

- Cada frase gerada precisa apontar para uma unidade citável recuperada.
- Números, datas, prazos, citações e verbos modais como pode, deve e é proibido passam por checagem determinística contra o trecho.
- O restante da frase passa por checagem de sustentação no trecho citado.
- Frase sem sustentação é removida. Se sobrar pouco, a resposta cai para só trechos.
- Citação inexistente ou fora dos trechos recuperados derruba a frase.

Criar um conjunto pequeno de frases sustentadas, não sustentadas e contraditas pelo trecho, incluindo citação plausível mas errada.

Critérios de aceite:

- O verificador é medido nesse conjunto antes de qualquer uso na interface.
- Resposta escrita continua desligada por padrão ao fim da fase, salvo decisão registrada com base nas métricas.
- Nenhuma frase exibida fica sem citação verificável.

Treinamento: nenhum obrigatório. Checagem determinística é regra. Modelo de sustentação pronto é inferência.

## 12. Fora do escopo

- Fine-tuning do LLM.
- Fine-tuning de embeddings.
- Aumentar o acervo sem critério de vigência e avaliação.
- Trocar SQLite por outro banco sem medição que justifique.
- Exibir percentual de confiança.
- Ligar resposta escrita como padrão.
- Depender de API externa para a busca funcionar.
- Prometer cobertura jurídica completa ou validação por especialista que não aconteceu.

## 13. Ordem sugerida de execução

1. Baseline congelada.
2. Avaliação com paráfrases e casos negativos.
3. Pesos por campo e consulta tratada.
4. RRF e reranqueamento leve.
5. Trilha hierárquica e referências cruzadas.
6. Piloto de vigência federal, que pode andar em paralelo depois da avaliação.
7. Fila de OCR.
8. Verificador de afirmações experimental.
9. Relatório da Fase 5 e atualização das limitações.

Regra de parada: se uma mudança não melhora o conjunto de desenvolvimento ou piora referência exata, ela não entra só porque é mais moderna. Resultado negativo registrado também é entrega.

## 14. Entregáveis

- Este plano em docs, seguindo a convenção atual do repositório.
- Conjunto de avaliação versionado, com divisão entre desenvolvimento e teste.
- Relatório de baseline.
- Relatório de comparação de busca por categoria.
- Arquivo revisável de sinônimos e regras de roteamento.
- Relatório de cobertura de vigência por esfera e estado.
- Fila de revisão de OCR ordenada por prioridade.
- Relatório final da Fase 5, incluindo o que foi descartado e por quê.
- Atualização das limitações com números novos, sem apagar as limitações antigas que continuarem verdadeiras.

## 15. Instruções para quem for executar

- Ler README, limitações e relatórios das fases anteriores antes de codar.
- Não alterar o texto oficial armazenado para melhorar busca. Melhorias vão na cópia indexável e nos metadados.
- Não criar estrutura paralela se já existir módulo equivalente. Adaptar ao desenho atual.
- Toda mudança de ranking precisa de flag ou caminho de volta.
- Registrar métricas antes e depois, por categoria de pergunta.
- Não ajustar nada usando o conjunto de teste congelado.
- Não marcar vigência como confirmada sem fonte, hash e data de verificação.
- Parar e relatar se um critério de aceite falhar, em vez de contornar o critério.
