# Treinamento e personalidade do JUSTINO

## A ideia em uma frase

O JUSTINO é um **professor**: a personalidade ensina simples, a lei vem do
acervo citado. Treinar o modelo é ensinar o **comportamento** (explicar para
leigo, citar a fonte, admitir quando não encontrou), não decorar todas as leis
nos pesos.

## Por que não treinar "com todas as leis e dados processuais"

1. **Lei decorada envelhece e alucina.** Modelo que memorizou artigo responde
   de memória, sem mostrar a fonte, e continua respondendo a redação antiga
   depois que a lei muda. No JUSTINO a lei é buscada no acervo na hora, com
   citação rastreável e aviso de vigência — isso é o produto.
2. **Dado processual de gente real não pode entrar.** Processo tem nome, CPF,
   história de vida e, às vezes, segredo de justiça. Treinar com isso expõe
   pessoas e cria risco jurídico para o dono. O que entra: lei e súmula de
   fonte oficial, casos **sintéticos** (inventados) e exemplos revisados.
3. **Treinar do zero custa milhões e fica pior** que um modelo aberto bom com
   ajuste fino (LoRA) de comportamento.

## Como a personalidade funciona hoje (sem treino)

`src/justino/persona.py` traz a personalidade pública: resposta direta
primeiro, porquê com citação, exemplo do dia a dia, próximo passo prático,
abstenção sem evidência. Ela vai em toda resposta gerada, local ou externa.
A persona privada (`config/personality.md`, fora do git) continua só na
máquina do dono e nunca sai para provedor externo.

## Como treinar (LoRA) quando houver GPU e exemplos revisados

1. **Exemplos revisados** em `.jsonl`, no formato de
   `treino/exemplos-semente.jsonl`: pergunta, evidências, resposta no jeito
   do JUSTINO, `fonte` e `licenca`. Quantidade útil para começar: centenas de
   exemplos bons e variados (consumidor, trabalho, família, trânsito,
   abstenções), revisados por humano. Exemplo gerado por IA só entra depois
   de conferido contra a evidência.
2. **Validação dura** (`src/justino/treino.py`): licença comercial obrigatória,
   citação dentro das evidências, nenhum identificador pessoal. Um exemplo
   ruim reprova o lote inteiro.
3. **Modelo-base com licença comercial** (Apache-2.0, MIT etc.), conferida no
   checkpoint exato — família conhecida pode ter tamanho com licença
   research/non-commercial, e esse não entra. O script recusa licença fora
   da lista.
4. **Treino:** `scripts/treino_lora.py` (GPU; Colab serve para modelo pequeno).
   Sai um adaptador LoRA + manifesto com hashes e licenças.
5. **Avaliação antes de usar:** rodar o conjunto de perguntas existente e um
   conjunto novo de leigos comparando base × adaptador: citação correta,
   abstenção quando deve, nenhuma referência inventada. Adaptador que piora
   qualquer um desses não entra no produto. Revisão jurídica continua
   pendente e necessária — treino não substitui jurista.

## Licenças e de quem é o produto

- **Modelo-base e dados de treino:** só licença que permita uso comercial,
  para o dono poder vender o JUSTINO sem dever satisfação ao provedor.
- **Código deste repositório:** hoje está sob **Apache-2.0**, que permite a
  qualquer pessoa usar, inclusive comercialmente. Se a decisão é "o Justino é
  meu e ninguém mais comercializa", isso exige trocar a licença das próximas
  versões (proprietária ou source-available não-comercial) — decisão do dono,
  registrada aqui como pendente. Versões já publicadas sob Apache-2.0
  continuam sob Apache-2.0 para quem já as pegou.
- **Acervo jurídico:** textos de fonte oficial, fora do repositório, seguindo
  as condições das fontes. Personalidade privada e conversas: fora do git.
