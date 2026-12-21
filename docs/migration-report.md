# Relatório de migração: JUSTINO (NotebookLM) para aplicação independente

Data: 21/12/2026. Responsável: Engenheiro Local, com autorização do dono do projeto (opção 2: leitura pela interface, sessão autenticada dele).
Estado na Fase 1: recuperação local concluída; nada foi alterado ou apagado na origem. **Atualização (Fase 2):** a coleta complementar oficial, a auditoria e a publicação (somente código, documentação, testes, dataset de avaliação e inventário sanitizado) estão descritas em `legal-sources-audit.md` e `phase2-report.md`. As pendências da seção 8 foram tratadas lá.

## 1. Método (só mecanismos normais da interface)

1. Abrir cada fonte do notebook "JUSTINO" no visualizador do NotebookLM.
2. Selecionar o texto exibido, copiar com `Ctrl+C` (tecla real) e ler a área de transferência do Linux.
3. Gravar cada cópia em arquivo `.md` local, sem edição, sem resumo, sem IA reescrevendo.
4. Conferir o tamanho da seleção contra o texto do visualizador (caracteres UTF-16 e caracteres não vazios).
5. Calcular SHA-256 dos arquivos gravados.

Nenhuma API privada, nenhum contorno de login. A fonte de instruções de personalidade abre como nota no painel "Observação", e foi copiada de lá.

## 2. O que o hash significa (e não significa)

Os SHA-256 em `docs/source-inventory.json` (19 arquivos jurídicos) são **do arquivo recuperado**. Não são necessariamente idênticos ao original, porque o visualizador mostra texto renderizado:

- marcas de Markdown (`#`, `**`, `---`) não aparecem no texto copiado;
- o cabeçalho (front matter) vem achatado numa linha;
- cada arquivo começa com o prefixo "Tab 1" do visualizador;
- o arquivo `09-sumulas-vinculantes-stf.md` tem 124 ocorrências do caractere U+E907, que é ícone da interface, não texto original (mantido no bruto; sai na normalização).

O hash serve para detectar mudança do arquivo **local** daqui para frente, não para provar identidade com o original.

## 3. Resultado por documento

23 de 23 itens recuperados (19 jurídicos + 4 não jurídicos privados). Em 16 dos 19 `.md` e em 2 das 3 conversas, o tamanho da seleção é igual ao do texto do visualizador. Nos demais, a diferença é só de espaços/quebras de linha e a contagem de caracteres não vazios é igual.

| Arquivo | Status | Observação |
|---|---|---|
| 01 Constituição Federal | recuperado | arts. 1 a 250 e ADCT presentes; texto do Planalto obtido em 20/10/2026 |
| 02a a 02h (CC, CP, CPC, CPP, CLT, CDC, CTN, ECA) | recuperado | CLT: seleção 646.133 vs. visualizador 646.151 (só espaço em branco) |
| 03 Constituição do Paraná | recuperado | baixada em 15/10/2026 |
| 04 Leis do Paraná 2026 | recuperado | cabeçalho diz 31 leis e marca como **parcial** |
| 05 Leis de Cascavel 2026 | recuperado | 156 leis conforme cabeçalho (7.880 a 8.055), sem repetição; 20 números da faixa ausentes; ruído de OCR no fim |
| 06 Leis federais tech/negócios | recuperado | diferença só de espaço em branco |
| 07 Leis federais cotidiano | recuperado | |
| 08 Trânsito e licitações | recuperado | |
| 09 Súmulas vinculantes STF | recuperado | 1 a 62 completas; atualização 22/05/2025 |
| 10a Súmulas STJ 1-324 | recuperado | 324 completas |
| 10b Súmulas STJ 325-676 | recuperado, **conteúdo defasado** | nome e cabeçalho dizem 325 súmulas, mas o texto termina na 649 (decisão de 28/04/2021); 650 a 676 ausentes. Termina numa súmula completa, então não parece truncamento da cópia; a origem não foi verificada |
| 11 Lei Orgânica de Cascavel | recuperado | rodapé de terceiro com data 26/10/2023; pode não ter emendas posteriores |
| Conversas (3) e instruções de personalidade (1) | recuperados | fora do acervo jurídico e do repositório (seção 5) |

Detalhes por arquivo (tamanho, hash, limitações, proveniência) estão em `docs/source-inventory.json`.

## 4. Divergência na contagem de fontes

| Onde aparece | Número |
|---|---|
| Painel de fontes (itens listados) | **23** (19 `.md` + 1 personalidade + 3 conversas) |
| Barra do chat | 23 |
| Resumo/lista de notebooks | 22 |
| Respostas antigas do chat | 12 |

Conclusão pelo inventário: o notebook tem **23 itens**. O "22" vem do resumo gerado em 20/12, provavelmente desatualizado; o "12" é de respostas antigas, de quando havia menos fontes. **A causa exata do "22" não foi verificada.**

## 5. Conversas do Gemini e personalidade

- As 3 conversas importadas ficam fora do acervo jurídico e do repositório. Não são fontes oficiais e não entram no índice de busca jurídica. Têm dado pessoal e de negócio.
- "Personalizar notebook" tem só título "JUSTINO", capa e resumo personalizado (nenhum definido). "Configurar as conversas" está em Padrão/Padrão, sem instruções próprias. **Portanto não há instrução escondida lá.** As instruções de personalidade ficam só em arquivo local, fora do repositório. Fechei os diálogos sem salvar nada.

## 6. Auditoria de integridade

- Recomputação dos SHA-256: todos batem com o inventário; nenhum hash repetido.
- Sem caracteres de substituição (U+FFFD) nem de uso privado, exceto os 124 U+E907 do arquivo 09.
- **Atualidade até 31/12/2026 NÃO está provada.** Datas de coleta: federais 13/10/2026, CF 20/10/2026, Paraná e STF 15/10/2026, Paraná leis e Cascavel 20/12/2026. Lei Orgânica: 2023. STJ: até 649.
- Não houve nova coleta de legislação (proibida sem autorização).

## 7. Redistribuição e publicação

O repositório é **público**. Por isso o `.gitignore` bloqueia `data/`, conversas, personalidade, `.env`, `*.db` e vetores.

- Leis, decretos e decisões judiciais são, em geral, textos oficiais sem proteção de direito autoral (Lei 9.610/98, art. 8º, IV; **conferido só de memória, não na fonte nesta sessão**).
- Compilações de terceiros têm licença/termos **não verificados**: repositório `ctresb/leis` (súmulas STF/STJ), `leismunicipa.is` (Lei Orgânica), OCR do material de Cascavel.
- Conversas e personalidade têm dado pessoal: não publicar.
- Recomendação: publicar só código, scripts de coleta/validação e o manifesto (inventário sem texto), e baixar o acervo de novo da fonte oficial para quem clonar. Decisão e publicação são do dono do projeto.

## 8. Pendências que dependem do dono do projeto

1. Autorizar (ou não) publicação no GitHub.
2. Autorizar atualização oficial das súmulas STJ 650 a 676 e conferência de Cascavel/Lei Orgânica (nova coleta).
3. Autorizar instalação de dependências para o teste de embeddings.
