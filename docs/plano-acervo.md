# Plano de ampliação do acervo

Meta do dono (25/12/2026): volumes de dados jurídicos públicos — lei, súmula e
jurisprudência — alimentando o acervo que o JUSTINO consulta e cita, e os
ciclos de treino/retreino da personalidade. Volume entra no lugar certo:
**acervo para citar, exemplos revisados para treinar comportamento**.

## Fontes oficiais e situação

| Fonte | O que tem | Coleta | Licença/uso |
|---|---|---|---|
| normas.leg.br (Congresso) | legislação federal artigo por artigo, texto vigente consolidado ("Compilação Monovigente"), 37 mil+ normas no catálogo do Senado | `scripts/coletar_acervo.py` pela API pública, URN Lex | dados publicados pelo Congresso (CC BY, com crédito); textos de lei são atos oficiais |
| Planalto | texto compilado oficial | derruba cliente automatizado; só conferência manual | atos oficiais |
| STF | 63 súmulas vinculantes | portal oficial; já no acervo até a 62, conferir a 63 e novas | decisões judiciais são atos oficiais |
| STJ | 676 súmulas, repetitivos, Jurisprudência em Teses | SCON/PDF oficial; súmulas já no acervo | idem |
| TST, TRFs, TJs | súmulas e teses regionais | próxima etapa, tribunal por tribunal | idem |
| CNJ DataJud | metadados de processos | **fora do produto comercial**: termo de uso veda exploração comercial e não traz inteiro teor | não comercial |
| Processos de terceiros | peças, dados pessoais, segredo de justiça | **nunca** | sigilo/LGPD |

## Etapas

1. **Catálogo prioritário federal** (`config/acervo_fontes.json`, 86 normas):
   códigos e leis do cotidiano — consumidor, trabalho, família, previdência,
   trânsito, tributário, penal — incluindo as lacunas da auditoria
   (Lei 14.133, 11.101, 8.429, Código Eleitoral). Coleta com proveniência
   (URL/URN, data, SHA-256, artigos reconhecidos) em `data/` (não versionado).
2. **Ingestão e medição:** segmentar em unidades citáveis, indexar (FTS5) e
   medir com o conjunto de perguntas existente + perguntas novas de leigo
   antes/depois. Acervo maior que piora a busca não entra.
3. **Jurisprudência pública:** súmulas STF/STJ atualizadas, repetitivos do STJ
   e teses, sempre com tribunal, data e situação (em vigor/cancelada).
4. **Expansão por ano/tema:** o catálogo do Senado tem dezenas de milhares de
   normas; expandir por relevância para a pessoa comum primeiro (não por
   volume cego), registrando vigência quando a fonte declarar.
5. **Ciclo treino/retreino:** cada ampliação gera exemplos novos de ensino a
   partir de casos sintéticos baseados nas normas novas → revisão humana →
   dataset validado → LoRA → avaliação comparando antes/depois → só entra se
   melhorar citação e abstenção. Repetir.

## Regras que não mudam com o volume

- Nada de dado pessoal ou processual de gente real no acervo nem no treino.
- Toda unidade citável guarda fonte oficial, data de coleta e situação de
  vigência quando conhecida; presença no acervo não é prova de vigência.
- Texto baixado fica fora do repositório público; o que se versiona é o
  catálogo, o coletor e o manifesto de proveniência.
