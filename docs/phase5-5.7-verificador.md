# Fase 5 · Tarefa 5.7 · Verificador de afirmações (experimental)

Data: 26 de dezembro de 2026. **Revisão jurídica: pendente.**
Resposta escrita continua **desligada por padrão**; só trechos é o padrão do produto.
O verificador só roda com `JUSTINO_VERIFICADOR=1` (ou `Agent(verificador=True)` em teste).

## O que é

`src/justino/verificador.py` checa **cada frase** da resposta escrita contra o trecho
**citado** (não contra o conjunto todo), reusando o `Agent.validate` existente para a
resposta inteira — sem duplicar regra:

1. citação presente e existente entre as evidências recuperadas;
2. números com unidade, datas e valores existem no trecho citado ou na pergunta
   (número por extenso convertido; "dias úteis" sem "úteis" no trecho é barrado —
   erro real da rodada 3 de treino);
3. mesmo número+unidade repetido na frase sem repetir no trecho é barrado
   (multa de 40% duplicada, erro real observado);
4. modalidade compatível: proibição/obrigação/permissão/direito da frase não pode
   contradizer nem inventar força que o trecho não tem ("poderá" virando "deve",
   "é vedado" virando "é permitido");
5. negação que mira termo afirmado no trecho ("não é devida" contra "será devida");
6. sustentação lexical: fração mínima (0,5, o `MIN_ANCORAGEM` já existente) das
   palavras de conteúdo da frase aparece no trecho citado ou na pergunta, com
   expansão pelo léxico de sinônimos revisável da 5.2.

Frase que falha é **removida**; se não sobrar frase, o agente abstém e vale só
trechos. Nenhuma frase exibida fica sem citação verificável quando ligado.

**Sem modelo de sustentação:** nenhum modelo leve de entailment com licença
comercial verificada para português jurídico foi confirmado neste ambiente; o
verificador é determinístico/lexical e a medição abaixo mostra onde ele erra.

## Conjunto de medição

`eval/dataset/fase5_afirmacoes.jsonl`: **60 frases** — 20 sustentadas, 20 não
sustentadas, 20 contraditas — incluindo citação plausível mas errada, citação
inexistente, frase sem citação e os erros reais já observados ("dias úteis",
"indenização por tempo de serviço", multa duplicada). Evidências são trechos
curtos fiéis ao dispositivo citado; `revisor: pendente` em todos.

**Limitação da medição, dita sem rodeio:** o conjunto foi escrito na mesma rodada
e as regras foram ajustadas olhando os erros dele. É conjunto de desenvolvimento
do verificador, **sem holdout independente** — os números abaixo são teto otimista,
não prova de generalização. Um conjunto novo, escrito por outra pessoa (idealmente
com revisão jurídica), é o próximo passo antes de ligar isso para usuário.

## Resultado (26/12/2026, `python scripts/avaliar_verificador.py`, 2 execuções idênticas)

| Classe | n | Acertos | Acurácia |
|---|---|---|---|
| sustentada | 20 | 20 | 1,0 |
| nao_sustentada | 20 | 18 | 0,9 |
| contradita | 20 | 20 | 1,0 |
| **geral** | **60** | **58** | **0,9667** |

Remoção de frase ruim: **precisão 1,0 · revocação 0,95** (38 de 40 frases ruins
removidas; 0 frases boas derrubadas à toa).

As 2 frases ruins que passaram são acréscimos com vocabulário do trecho:
obrigação de pagar condomínio/IPTU atribuída ao locador (ancoragem 0,5) e direito
a transporte gratuito atribuído ao ECA (ancoragem 0,6). Sustentação lexical não
distingue "mesmo assunto" de "mesma afirmação" — é exatamente o buraco que um
modelo de sustentação ou revisão humana cobriria.

## Decisão

O verificador **não entra no padrão**. Fica atrás de flag desligada, medido e com
limitação registrada. Ligar para usuário exige: conjunto de frases independente
(holdout), revisão jurídica dos exemplos e decisão registrada com base nessa
medição nova. Até lá, só trechos continua sendo a resposta do produto.
