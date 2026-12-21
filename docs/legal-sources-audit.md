# Auditoria das fontes jurídicas (complemento oficial)

Data: 21/12/2026. **O acervo não está provado atualizado até 31/12/2026**, data que ainda não ocorreu. As datas de coleta de cada fonte estão abaixo; fora delas, nada foi verificado.

Os arquivos recuperados originalmente foram preservados. Os documentos complementares ficam em pasta separada (`data/supplementary/`), com URL, data/hora, tamanho e SHA-256 registrados pelos arquivos `*downloads*.json` de cada coleta. Nenhum desses arquivos é versionado.

## 1. Súmulas do STJ (prioridade 1)

| Item | Resultado |
|---|---|
| Fonte | PDF oficial "Enunciados", publicado em 05/12/2025, e portal do STJ consultado em 21/12/2026 |
| Faixa | 1 a 676 sem lacunas; **650 a 676 estavam ausentes** do acervo recuperado e agora vêm da fonte oficial |
| Posteriores a 676 | **Nenhuma encontrada**: o portal mostrou "676 súmulas encontradas" em 21/12/2026 (só isso foi verificado; não há garantia de que o portal esteja atualizado em tempo real) |
| Canceladas/revogadas | **30** (29 canceladas e a 357 revogada): 61, 68, 91, 94, 142, 152, 157, 174, 183, 212, 217, 222, 230, 256, 263, 276, 321, 343, 348, 357, 366, 408, 418, 421, 469, 470, 497, 512, 528, 603. **Nenhuma estava marcada no acervo recuperado** (por exemplo a 528 aparecia como ativa) |
| Alteradas | 203, 309, 323, 545, 630 (sinalizadas como `alterada_no_stj`) |
| Texto recuperado x oficial | das 649 súmulas do acervo recuperado, **1 difere** do texto oficial (a 111, com fragmentos "()" no texto recuperado); comparação pelos primeiros 200 caracteres normalizados |

Uso no banco: as 676 unidades vêm do texto oficial; o acervo recuperado só contribui com órgão julgador e data da decisão.

## 2. Leis municipais de Cascavel: números ausentes (prioridade 2)

O acervo recuperado cobre 7.880 a 8.055 com 20 números ausentes. Nem todos são leis publicadas.

| Situação | Números | Fonte |
|---|---|---|
| Existem no portal da Câmara, mas não no sistema SAPL; PDFs são imagens (sem texto) | 7950 a 7959 e 7965 a 7969 (15 leis) | portal da Câmara |
| Existem no SAPL, ausentes do acervo recuperado | 8053 e 8054 | SAPL (texto extraído da camada de texto dos PDFs) |
| **Sem registro nas duas fontes consultadas** | 7919, 7949, 8050 | SAPL e portal da Câmara |

Para 7919, 7949 e 8050 **não se pode concluir** que sejam leis inexistentes: o Diário Oficial do Município **não foi consultado**. As 15 leis só do portal entram no banco apenas com a ementa (`somente_ementa`).

## 3. Ruído de OCR (prioridade 3)

Dos 158 PDFs de leis ordinárias de 2026 no SAPL, **76 têm camada de texto** (mais de 300 caracteres) e **82 são imagens**. Pela proporção de palavras funcionais do português como indicador **grosseiro** (referência: CF = 0,303), 32 dos 76 ficaram abaixo de 0,25 e 49 abaixo de 0,30; ou seja, a camada de texto de muitos PDFs também tem ruído. **Não foi possível corrigir o ruído sem um motor de OCR**, e instalar um não estava autorizado. As leis afetadas continuam sinalizadas com `texto_com_ruido_ocr`.

Pendente de decisão do responsável: autorizar a instalação de um OCR (para 82 PDFs do SAPL, 15 leis só do portal e 2 leis complementares) ou aceitar a limitação.

## 4. Lei Orgânica de Cascavel e emendas (prioridade 4)

- Consolidada oficial (PDF de 74 páginas, criado em 26/10/2023, baixado em 21/12/2026): cita emendas até a **30/2023**; o art. 67-A aparece com a redação antiga e a nova lado a lado. Os artigos 1 a 197 estão segmentados do texto oficial.
- **Emendas 31 (06/11/2023) e 32 (22/12/2023) não estão integradas** à consolidada. Entram no banco como unidades próprias (`CAS-ELO-31`, `CAS-ELO-32`), com texto de camada de OCR com erros de acentuação (`texto_com_ruido_ocr`).
- Há duas leis complementares de 2026 (139 e 140), em PDF de imagem, que **não foram lidas**.
- Correção de uma afirmação anterior minha: eu disse que o cabeçalho da consolidada citava "até a Emenda 27/2018" e que as emendas 29 a 32 não estavam integradas. O correto é: 29 e 30 estão integradas, 31 e 32 não, e o texto "27/2018" não foi encontrado no arquivo.
- A LOM do banco é sinalizada `consolidacao_possivelmente_desatualizada`: pode haver emendas posteriores a dezembro de 2023 que **não foram buscadas além da lista do SAPL**.

## 5. Vigência, revogação e alteração (prioridade 5)

Verificado: marcas textuais "(Revogado…)", "(Redação dada…)", "(Vetado)" nos textos e o estado `CANCELADA/REVOGADA/ALTERADA` das súmulas do STJ. **Não verificado:** consulta de cada norma federal e estadual ao Planalto e à Assembleia para saber a redação vigente hoje. O Planalto não respondeu a `curl` nesta máquina (tempo esgotado); só uma página (Lei 9.610) foi aberta pelo navegador. Normas municipais carregam `vigencia_nao_verificada`.

Datas de coleta dos arquivos recuperados (do cabeçalho deles): federais 13/10/2026, Constituição Federal 20/10/2026, Paraná e STF 15/10/2026, leis do Paraná e de Cascavel 20/12/2026. O que mudou depois dessas datas **não está no acervo**.

## 6. Condições de redistribuição (prioridade 6)

- **Verificado** em 21/12/2026 no texto da Lei 9.610/1998 (Planalto), art. 8º, IV: não são objeto de proteção como direitos autorais "os textos de tratados ou convenções, leis, decretos, regulamentos, decisões judiciais e demais atos oficiais".
- **Não verificado:** termos de uso dos portais (STJ, Câmara, SAPL, Planalto) e a situação autoral de compilações de terceiros usadas no acervo recuperado (repositório de súmulas, consolidação da Lei Orgânica por site privado, material com OCR). Compilações podem ter direitos próprios.
- **Decisão adotada:** o repositório público **não contém nenhum texto do acervo** (nem o recuperado, nem o complementar). Quem clonar precisa obter os textos das fontes oficiais. A decisão de publicar o complemento oficial, que é a parte de menor risco, cabe ao responsável do projeto.
