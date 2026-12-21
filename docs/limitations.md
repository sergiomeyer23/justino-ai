# Limitações jurídicas e técnicas

Este sistema **recupera e cita texto**. Não dá parecer jurídico. Toda saída deve ser conferida por profissional habilitado.

## Jurídicas

1. **Atualidade não provada.** O acervo reflete datas de coleta entre 13/10/2026 e 21/12/2026, por fonte (ver `legal-sources-audit.md`). Nada garante que esteja atualizado; não se afirma atualização até 31/12/2026.
2. **Vigência não resolvida.** O sistema repassa marcas do texto (revogado, alterado, cancelada) e avisa que a vigência não foi verificada. Não calcula a redação vigente numa data nem resolve sucessão de leis no tempo.
3. **Hierarquia, competência e jurisdição são indicativos.** O banco guarda esfera (federal, estadual, municipal, tribunal) e um nível hierárquico heurístico de 1 a 9. Isso **não resolve conflito de normas** (por exemplo, competência concorrente, norma geral x específica, interpretação conforme): são análises que exigem jurista.
4. **Súmula vinculante x comum.** Distinguidas pela fonte (STF-SV x STJ). A súmula comum é tratada como jurisprudência persuasiva, mas o alcance real depende do caso; o sistema não analisa precedentes obrigatórios de outras fontes (recursos repetitivos, IRDR etc.), que **não estão no acervo**.
5. **Legislação e interpretação.** O sistema só devolve texto de lei ou súmula; qualquer resposta que pareça interpretação é a do usuário. Não há doutrina nem jurisprudência além das súmulas.
6. **Lacunas do acervo.** Sem Lei 14.133 (licitações; só aparece citada em outras normas, e o sistema a classifica como "apenas mencionada"), Lei 11.101 (falências), Lei 8.429 (improbidade), Código Eleitoral e outras. Leis municipais de Cascavel: as Leis 7.919 e 7.949 foram recuperadas por OCR na Fase 3; a 8.050 não foi encontrada (isso não prova que não exista); 15 só com ementa; texto de OCR com 33 documentos e 97 páginas para revisão humana. Súmulas do STJ: até a 676 (05/12/2025); STF: só as vinculantes 1 a 62.
6a. **Vigência confirmada só para 20 normas federais** (API de dados abertos do Senado). As outras 225 ficam "vigência não verificada". Seis textos federais do acervo podem estar desatualizados em relação à fonte oficial (DL 2.848, LC 123, Leis 10.406, 13.874, 8.069, 9.605) e não foram substituídos.
7. **Lei Orgânica de Cascavel** sem as emendas 31 e 32 integradas ao texto consolidado.

## Técnicas

1. **Avaliação pequena e enviesada.** Dataset de 100 perguntas escrito pelo desenvolvedor, com 76% de sobreposição de termos com a resposta (viés a favor da busca lexical). Referências conferidas por programa, **não por jurista**. Conjunto leigo: 20 perguntas, só federal e súmulas.
2. **Uma única unidade-alvo por pergunta**, enquanto outras podem ser válidas: as métricas tendem a subestimar todos os sistemas.
3. **Portão de abstenção feito depois de ver o dataset**; o holdout (12 perguntas negativas) mostrou 2 falhas.
4. **Trechos truncados** pelo MiniLM (128 tokens): unidades longas são cortadas para o vetor.
5. **Índice sem nome popular da norma** (só o número), o que enfraquece buscas em linguagem natural.
6. **Geração por modelo de linguagem.** Avaliada só com `qwen2.5:1.5b` (CPU), que é pequeno e provavelmente inadequado para uso jurídico: abstenção indevida de 26%, alerta de status em só 31% dos casos pertinentes, 71% aprovadas pelo validador (que só checa estrutura, não correção jurídica). O modelo `qwen2.5vl:3b` não carregou na memória disponível e não foi avaliado. **Revisão jurídica humana das respostas: pendente.** Duas regras do validador foram criadas depois de ver as respostas do conjunto `test`; esses números não são cegos para elas.
7. **Latência de uma máquina só**, sem concorrência; sem teste de carga.
8. **OCR:** Tesseract 5.3.4 em português. Confiança média 89,8, mínima 57,1; tabelas e anexos são os pontos fracos. Nenhuma correção automática foi feita: o texto de OCR pode conter erros de caractere em trechos marcados para revisão.
9. **Sem autenticação nem controle de acesso** na API de protótipo (`src/justino/api.py`, só local): não expor na internet.
10. **Segurança contra injeção de prompt:** o conteúdo do acervo é tratado como dado, com quarentena de trechos que dão ordens a IA. Os 21 casos de teste foram escritos por quem construiu as defesas; 0 falhas **não prova** segurança.
11. **Conjunto independente de avaliação não existe ainda** (Seção 6 da missão). O kit está em `eval/independent/`, mas depende de voluntários e de um jurista. Até lá, as comparações entre abordagens usam as 100 perguntas históricas, escritas com acesso ao acervo.
12. **Nenhuma abordagem diferente da lexical foi melhor de forma significativa** em linguagem natural; o benchmark estrutural (consulta por referência) mede só a cobertura do analisador.
13. **Nomes populares** só para leis verificadas em fonte oficial; nomes ambíguos ("lei de licitações") não são resolvidos.
