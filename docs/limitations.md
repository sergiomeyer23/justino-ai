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
6b. **Acervo federal novo (Fase 5.5, 26/12/2026): 78 das 86 normas confirmadas** por igualdade de hash com a Compilação Monovigente do normas.leg.br na data da verificação (12.258 dispositivos confirmados, 299 revogados marcados, 536 não verificados). **8 normas seguem "vigência não verificada"** porque a fonte só oferece a publicação original, sem compilação atual (Leis 14.133, 14.597, 14.181, 12.010, 14.601, 14.620, 7.357 e LC 166): o texto delas pode não incorporar alterações posteriores. O cruzamento com o Senado falhou nesta rodada (403) e foi registrado sem insistência. "Confirmada" não detecta revogação tácita nem é validação jurídica (ver `phase5-5.5-vigencia.md`).
6c. **Ruído/OCR (Fase 5.6, 26/12/2026):** o acervo federal novo é texto digital e quase não tem OCR; a fila de revisão (`config/fila_ocr.json`) tem 4 itens, com a Lei do Cheque no topo (nenhum artigo reconhecido, só cabeçalho de 26.826 caracteres). A amostra conferida contra o normas.leg.br deu CER 0 nos 3 trechos ruins: **a própria fonte oficial carrega o ruído** (`Art . 1º`, `Art. l97`, `l995`), então recoleta não limpa e nenhum texto foi corrigido sem item aprovado com trilha. O acervo original com OCR de verdade (municipal/estadual) continua fora deste clone e sem fila medida aqui (ver `phase5-5.6-ocr.md`).
7. **Lei Orgânica de Cascavel** sem as emendas 31 e 32 integradas ao texto consolidado.

## Técnicas

1. **Avaliação pequena e enviesada.** Dataset de 100 perguntas escrito pelo desenvolvedor, com 76% de sobreposição de termos com a resposta (viés a favor da busca lexical). Referências conferidas por programa, **não por jurista**. Conjunto leigo: 20 perguntas, só federal e súmulas.
2. **Uma única unidade-alvo por pergunta**, enquanto outras podem ser válidas: as métricas tendem a subestimar todos os sistemas.
3. **Portão de abstenção feito depois de ver o dataset**; o holdout (12 perguntas negativas) mostrou 2 falhas.
4. **Trechos truncados** pelo MiniLM (128 tokens): unidades longas são cortadas para o vetor.
5. **Índice sem nome popular da norma** (só o número), o que enfraquece buscas em linguagem natural.
6. **Geração por modelo de linguagem.** Avaliada só com `qwen2.5:1.5b` (CPU), que é pequeno e provavelmente inadequado para uso jurídico: abstenção indevida de 26%, alerta de status em só 31% dos casos pertinentes, 71% aprovadas pelo validador da Fase 3 (que só checa estrutura, não correção jurídica). O modelo `qwen2.5vl:3b` não carregou na memória disponível e não foi avaliado. **Revisão jurídica humana das respostas: pendente.** Duas regras do validador foram criadas depois de ver as respostas do conjunto `test`; esses números não são cegos para elas.
7. **Latência de uma máquina só**, sem concorrência; sem teste de carga.
8. **OCR:** Tesseract 5.3.4 em português. Confiança média 89,8, mínima 57,1; tabelas e anexos são os pontos fracos. Nenhuma correção automática foi feita: o texto de OCR pode conter erros de caractere em trechos marcados para revisão.
9. **No modo padrão (local) a API não tem autenticação** (`src/justino/api.py`): não expor na internet. A exceção é o modo publicado (`JUSTINO_PRODUCAO=1`): código de acesso, limite por minuto e só trechos ([`deploy-gratis.md`](deploy-gratis.md)). O código é compartilhado, não é conta por pessoa.
10. **Segurança contra injeção de prompt:** o conteúdo do acervo é tratado como dado, com quarentena de trechos que dão ordens a IA. Os 21 casos de teste foram escritos por quem construiu as defesas; 0 falhas **não prova** segurança.
11. **Conjunto independente de avaliação não existe ainda** (Seção 6 da missão). O kit está em `eval/independent/`, mas depende de voluntários e de um jurista. Até lá, as comparações entre abordagens usam as 100 perguntas históricas, escritas com acesso ao acervo.
12. **Nenhuma abordagem diferente da lexical foi melhor de forma significativa** em linguagem natural; o benchmark estrutural (consulta por referência) mede só a cobertura do analisador.
13. **Nomes populares** só para leis verificadas em fonte oficial; nomes ambíguos ("lei de licitações") não são resolvidos.

## Interface web (Fase 4)

14. **A interface não valida nada juridicamente.** Ela mostra o que o motor de recuperação e o validador produzem. Os avisos de "experimental" e "não substitui advogado" são fixos em todas as páginas.
15. **Sem indicador de confiança, de propósito.** Não existe metodologia validada; os selos mostram fatos (presença, classe de integridade, data da verificação), não probabilidade de acerto.
16. **O modo "resposta escrita pela IA local" descarta muita coisa.** Com `qwen2.5:1.5b`, as duas perguntas de teste da Fase 4 (Súmula 528 e art. 5º, X) foram descartadas pelo validador e a interface mostrou só os trechos. Isso é o comportamento seguro esperado, mas significa que o modelo atual **pouco ajuda**. O modo "só trechos" (recuperação, sem geração) é o que funciona melhor hoje.
17. **As métricas da Fase 3 não foram refeitas** depois das três regras novas do validador (cópia do exemplo do prompt, resposta que não cita o dispositivo pedido, frase sem apoio no trecho citado). Os 71,3% de aprovação e 25,7% de abstenção indevida valem para o validador anterior. Essas regras tendem a descartar mais.
18. **Uma consulta de modelo por vez.** A segunda recebe "ocupado" (429). Latência de 18 s a 58 s na CPU; a interface mostra o tempo e permite cancelar.
19. **Histórico e feedback são locais.** Histórico no `localStorage` do navegador (pode ser pausado e apagado); feedback em `data/feedback.db`, fora do git. O texto da pergunta só é gravado no feedback se a pessoa marcar a opção. Nada tem criptografia: quem usa o computador pode ler.
20. **Segurança de interface:** o CSP estático precisa de `'unsafe-inline'` em scripts (limitação do Next.js sem nonce por requisição); o restante (sem HTML injetado, cabeçalhos, lista de caminhos permitidos no proxy, verificação de origem e de host) reduz o risco, mas **não foi um teste de intrusão**. Fora do modo publicado com código de acesso, é só para uso local.
21. **Testes de navegador:** verificados à mão em tela larga (1905 px) e em 390 px de largura (capturas), mais testes automatizados de componentes com `fetch` simulado. Não há teste automatizado de ponta a ponta com navegador real, nem teste com leitor de tela; acessibilidade foi verificada por contraste calculado, semântica e foco por teclado em código, não por auditoria de especialista.

