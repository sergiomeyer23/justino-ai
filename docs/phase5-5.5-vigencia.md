# Fase 5 · Tarefa 5.5 — Vigência versionada por dispositivo

Data: 26/12/2026 (verificação executada em 2026-12-27T01:52Z)
Status: feita. Revisão jurídica continua pendente.

## O que foi construído

- `src/justino/vigencia.py` — modelo por dispositivo (`vigencia_dispositivo`:
  unit_id, norm_id, URN LexML, versão do texto, início/fim de vigência quando
  conhecidos, ato que alterou/revogou, estado, fonte, hash do texto, data da
  verificação, observação) e por norma (`vigencia_norma`), com migração
  compatível: banco antigo sem as tabelas continua funcionando e nada vira
  confirmado sem registro. Espelho em `norm_status`/`unit_status` para o selo
  existente: selo de "vigência conferida" só aparece com fonte+hash+data.
- `scripts/verificar_vigencia.py` — job reproduzível. Fonte primária:
  normas.leg.br (Congresso), metadados por URN LexML e texto da versão que a
  fonte declara atual (Compilação Monovigente) ou, sem ela, da publicação
  original. Um pedido por vez, com pausa de 1 s. Gera o registro versionado
  `config/vigencia_federal.json` e a fila de revisão
  `config/fila_revisao_vigencia.json`. `--aplicar <db>` grava o registro no
  banco. O texto armazenado nunca é alterado pelo job.
- API: `/api/unidade/{id}` devolve o campo `vigencia` do dispositivo.

## Regra de decisão (antes de medir)

| Situação | Estado |
| --- | --- |
| Revogação total registrada na fonte oficial | `revogada` |
| Fonte falhou / texto indisponível | `nao_verificada` (falha nunca confirma) |
| Texto da fonte difere do armazenado | `divergencia_aguardando_revisao` (fila; texto intacto) |
| Texto igual, mas fonte só tem publicação original | `nao_verificada` (alterações podem não estar incorporadas) |
| Texto igual à compilação atual da fonte | `confirmada` (com fonte, hash e data) |

Dispositivo marcado revogado no texto compilado é `revogada` mesmo dentro de
norma confirmada. Confirmada sem fonte+hash+data é recusada na gravação.

## Resultado medido (86 normas federais do acervo novo)

Verificação em 26/12/2026 contra o normas.leg.br:

- **78 normas confirmadas** — texto armazenado idêntico (hash SHA-256 do texto
  normalizado) à Compilação Monovigente que a fonte declara atual.
- **8 normas não verificadas** — a fonte só oferece a publicação original,
  sem compilação atual; o texto confere com o original, mas alterações
  posteriores podem não estar incorporadas: Lei 14.133/2021 (Licitações),
  Lei 14.597/2023 (Esporte), Lei 14.181/2021 (Superendividamento),
  LC 166/2019 (Cadastro Positivo), Lei 12.010/2009 (Adoção),
  Lei 14.601/2023 (Bolsa Família), Lei 14.620/2023 (Minha Casa Minha Vida)
  e Lei 7.357/1985 (Cheque).
- **0 divergências** e **0 revogações totais** nesta rodada; fila de revisão
  vazia. Divergência futura entra na fila sem tocar o texto.
- Por dispositivo (13.093 unidades): **12.258 confirmadas, 299 revogadas**
  (marcadas no texto compilado), **536 não verificadas** (as 8 normas acima).
- Cobertura por esfera: federal 78/86 confirmadas. Estadual, municipal e
  tribunal não estão neste acervo/banco — sem número, não estimado. A meta
  do plano (100 normas federais verificadas) exige ampliar o catálogo além
  das 86; o mecanismo está pronto para isso.

## Cruzamento que falhou (registrado, sem insistir)

A segunda fonte planejada, Senado Federal Dados Abertos, recusou a primeira
consulta neste ambiente (403 do proxy). O job registrou a falha, não martelou
as outras 85 e seguiu só com a fonte primária. Consequência honesta: nesta
rodada não houve cruzamento de revogação total pelo Senado; a confirmação
repousa na compilação atual do Congresso + igualdade de hash. Rodar o job
num ambiente onde o Senado responda completa o cruzamento sem mudar o código.

## Limitações que continuam verdadeiras

- **Revogação tácita e interpretação não são detectadas.** "Confirmada"
  significa "o texto confere com a compilação atual da fonte oficial na data
  registrada", não validação jurídica.
- A compilação do normas.leg.br tem valor jurídico não oficial
  (`UnofficialLegalValue` nos metadados da própria fonte); o Diário Oficial
  continua sendo a referência última.
- Início/fim de vigência por dispositivo só são preenchidos quando
  conhecidos; nos demais casos ficam nulos, nunca chutados.
- As 8 normas sem compilação atual são o risco concreto: o texto delas pode
  estar desatualizado em relação a alterações posteriores à publicação
  original, e a interface continua dizendo "vigência não verificada".

## Testes

`tests/test_fase5_5_5_vigencia.py` (5 testes): decisão de estado; confirmada
sem fonte/hash/data recusada; dispositivo revogado dentro de norma confirmada
nunca aparece como vigente; divergência não altera o texto nem vira selo;
revogada e norma sem registro. Suíte completa no relatório da entrega.
