# Modelo externo (opcional, desligado por padrão)

O JUSTINO nasceu só-trechos / modelo local. Desde a 0.6.0 ele **pode** usar um
provedor externo compatível com OpenAI (por exemplo a Free AI), mas só se o
dono ligar de propósito. Nada muda sem as quatro variáveis:

```bash
JUSTINO_LLM=externo:<nome-do-modelo>
JUSTINO_LLM_BASE_URL=https://<endereço-da-api>/v1   # HTTPS obrigatório
JUSTINO_LLM_API_KEY=<chave>                          # só variável de ambiente, nunca no código
JUSTINO_LLM_EXTERNO_ACEITE=1                         # o dono aceita o envio descrito abaixo
```

## O que sai da máquina (e o que não sai)

Sai, depois da limpeza de `src/justino/privacidade.py`:

- a **pergunta limpa**: CPF/CNPJ (com dígito verificador conferido), e-mail,
  telefone, CEP, RG, número de processo (CNJ) e nome rotulado ("meu nome é…")
  viram marcadores `[CPF]`, `[EMAIL]` etc.;
- os **trechos de lei citados** como evidência (texto público, também limpos).

Não sai: a persona privada, o acervo inteiro, a conversa (não há histórico no
servidor) e a chave de API (só no cabeçalho da chamada).

**Bloqueio na incerteza:** se restar um número que pode ser documento/processo
mas não foi reconhecido com certeza (CPF com dígito errado, cartão, número
longo), o modelo externo **não é chamado** e a resposta é a abstenção com o
motivo. A pessoa pode reformular ou usar o modo só-trechos.

**Aceite de quem pergunta:** a API recusa (`422 aceite_externo_necessario`) o
modo agente com modelo externo sem `aceite_externo: true`; a tela mostra o
aviso de que o provedor pode usar o texto para treinar modelos e só libera o
botão depois da confirmação.

## Limites honestos

- A limpeza é por regras: nome próprio sem rótulo ("falei com João Silva") não
  é detectável. Por isso o modo externo continua atrás do código de acesso na
  versão publicada e o aviso pede para não digitar dados de terceiros.
- A qualidade jurídica da resposta continua dependendo do validador
  (fail-closed) e **não** há validação por jurista. Modelo externo fraco pode
  ter a maioria das respostas descartada — isso é o comportamento esperado.
- Na versão publicada, sem as variáveis acima, continua valendo só-trechos:
  `JUSTINO_PRODUCAO=1` ignora `ollama:` e qualquer configuração incompleta do
  externo vira erro de configuração, não envio silencioso.
