# Limitações jurídicas e técnicas

Este sistema **recupera e cita texto**. Não dá parecer jurídico. Toda saída deve ser conferida por profissional habilitado.

## Jurídicas

1. **Atualidade não provada.** O acervo reflete datas de coleta entre 13/10/2026 e 21/12/2026, por fonte (ver `legal-sources-audit.md`). Nada garante que esteja atualizado; não se afirma atualização até 31/12/2026.
2. **Vigência não resolvida.** O sistema repassa marcas do texto (revogado, alterado, cancelada) e avisa que a vigência não foi verificada. Não calcula a redação vigente numa data nem resolve sucessão de leis no tempo.
3. **Hierarquia, competência e jurisdição são indicativos.** O banco guarda esfera (federal, estadual, municipal, tribunal) e um nível hierárquico heurístico de 1 a 9. Isso **não resolve conflito de normas** (por exemplo, competência concorrente, norma geral x específica, interpretação conforme): são análises que exigem jurista.
4. **Súmula vinculante x comum.** Distinguidas pela fonte (STF-SV x STJ). A súmula comum é tratada como jurisprudência persuasiva, mas o alcance real depende do caso; o sistema não analisa precedentes obrigatórios de outras fontes (recursos repetitivos, IRDR etc.), que **não estão no acervo**.
5. **Legislação e interpretação.** O sistema só devolve texto de lei ou súmula; qualquer resposta que pareça interpretação é a do usuário. Não há doutrina nem jurisprudência além das súmulas.
6. **Lacunas do acervo.** Sem Lei 14.133 (licitações), Lei 11.101 (falências), Lei 8.429 (improbidade), Código Eleitoral e outras. Leis municipais de Cascavel: 3 números sem registro (7919, 7949, 8050), 15 só com ementa, muitas com texto ruidoso. Súmulas do STJ: até a 676 (05/12/2025); STF: só as vinculantes 1 a 62.
7. **Lei Orgânica de Cascavel** sem as emendas 31 e 32 integradas ao texto consolidado.

## Técnicas

1. **Avaliação pequena e enviesada.** Dataset de 100 perguntas escrito pelo desenvolvedor, com 76% de sobreposição de termos com a resposta (viés a favor da busca lexical). Referências conferidas por programa, **não por jurista**. Conjunto leigo: 20 perguntas, só federal e súmulas.
2. **Uma única unidade-alvo por pergunta**, enquanto outras podem ser válidas: as métricas tendem a subestimar todos os sistemas.
3. **Portão de abstenção feito depois de ver o dataset**; o holdout (12 perguntas negativas) mostrou 2 falhas.
4. **Trechos truncados** pelo MiniLM (128 tokens): unidades longas são cortadas para o vetor.
5. **Índice sem nome popular da norma** (só o número), o que enfraquece buscas em linguagem natural.
6. **Respostas extrativas.** A "fidelidade" é trivial por construção; geração por modelo de linguagem **não foi avaliada**, e o modelo local (Ollama) não foi testado.
7. **Latência de uma máquina só**, sem concorrência; sem teste de carga.
8. **OCR:** nenhuma engine instalada; leis em imagem **não estão** no banco com texto.
9. **Sem autenticação nem controle de acesso** na API de protótipo (`src/justino/api.py`, só local): não expor na internet.
10. **Sem confiança em texto de fonte:** o conteúdo do acervo é dado, não instrução; ainda assim não há teste contra injeção de prompt, porque não há geração por modelo.
