# Fase 3: confiabilidade jurídica, recuperação e avaliação (relatório)

Data: 21/12/2026. Versão do código: 0.3.0.

**Resumo honesto.** A Fase 3 deixou o pipeline de OCR, a classificação de integridade normativa, a busca por referência e a abstenção bem mais robustos, e todos têm testes. A busca por linguagem natural **não melhorou de forma significativa**. A geração por modelo de linguagem foi **avaliada com um único modelo local pequeno (1,5 bilhão de parâmetros), que não é adequado para uso jurídico**. O segundo modelo local (3B com visão) não carregou na memória disponível. **O JUSTINO NÃO está juridicamente validado**: não houve revisão de jurista nem conjunto de perguntas independente.

## 1. Hipóteses

| # | Hipótese | Resultado |
|---|---|---|
| H1 | Ler o texto nativo do PDF e usar OCR só nas páginas escaneadas recupera leis que estavam fora do banco, com confiança registrada | **Confirmada** em 181 documentos (seção 3) |
| H2 | Separar "presença no acervo" de "vigência" evita afirmar vigência só porque o texto está no acervo | **Implementada e testada**; 225 de 245 normas continuam "vigência não verificada" |
| H3 | Identificar a referência citada (lei, súmula, artigo) e buscar direto melhora a recuperação | **Confirmada para consultas estruturadas** (MRR 0,69 → 1,0), **não confirmada em linguagem natural** (Δ −0,002) |
| H4 | Léxico de sinônimos jurídicos melhora a busca em linguagem natural | **Não confirmada** (Δ 0,000, IC95% [−0,030; 0,022]) |
| H5 | Busca híbrida (lexical + semântica) supera a lexical | **Não confirmada** (Δ MRR −0,050, IC95% [−0,123; 0,023]); R@10 sobe 0,044, também sem significância |
| H6 | O portão de abstenção antes do modelo evita respostas sobre normas ausentes ou só mencionadas | **Confirmada nos casos conhecidos** (Lei 14.133, Lei 8.050/2026, Súmula 999); amostra pequena |
| H7 | Um modelo local de 1,5B gera respostas citáveis e fiéis com a ajuda de um validador | **Parcialmente**: 71% passam no validador, mas o validador não mede correção jurídica (seção 8) |

## 2. Metodologia

- **Referência técnica:** a regra "avaliar a busca separada da geração" e "BM25 é o baseline" vêm do resumo da skill `huyen-ai-engineering` da biblioteca interna. Ver seção 11 sobre o que foi e não foi consultado.
- **Ordem de execução** (pedida pelo usuário): OCR e integridade, depois recuperação e abstenção, só então geração.
- **Intervalos de confiança:** bootstrap pareado por pergunta (10.000 reamostragens, semente 20261221) para MRR, R@10, nDCG; intervalo de Wilson para proporções.
- **Dados:** 100 perguntas históricas (`eval/dataset`), divididas em `dev` e `test`, escritas pela equipe técnica **com acesso ao acervo**. 90 são avaliáveis para recuperação (as 10 de abstenção não têm unidade-alvo). Não são o conjunto independente.
- **Banco:** reconstruído na Fase 3 (245 normas, 10.237 unidades citáveis, 16.299 trechos). A Fase 2 usou 241 normas.

## 3. OCR

Pipeline em `src/justino/ocr.py` e `ocr_ingest.py`, executado por `scripts/run_ocr.py`.

- Texto nativo (`pdftotext`) primeiro; classifica cada página como nativa ok, nativa suspeita, nativa curta com imagem ou digitalizada.
- Páginas digitalizadas: `pdftoppm` a 300 dpi e Tesseract 5.3.4 com idioma `por` (motor LSTM, `--oem 1`).
- Registra confiança por palavra, linha e página. Limiares de revisão: palavra < 60, linha < 70, página < 80.
- Páginas com confiança < 60 são giradas conforme a detecção de orientação e refeitas (35 páginas).
- Processa um documento por vez (memória controlada); os PDFs originais não são alterados; guarda SHA-256 e página de cada trecho; registra erros e documentos incompletos.
- **Nenhuma correção automática do texto jurídico, com modelo gerador ou regra.** Trecho duvidoso só é sinalizado para revisão humana.

Resultado da execução final: 181 documentos, 555 páginas (203 com texto nativo, 352 por OCR), 0 falhas, 0 documentos incompletos, 1.091 s, pico de memória por processo filho 148 MB. Confiança média 89,8; mínima 57,1 (tabelas de anexo da Lei 8.041). **33 documentos e 97 páginas pedem revisão humana.** Detalhes em [`phase3-integrity-report.md`](phase3-integrity-report.md).

Efeito: as Leis municipais 7.919 e 7.949, que na Fase 2 estavam sem texto, agora estão no banco como "integral". Isso é presença no acervo, não vigência.

## 4. Integridade normativa

Código em `src/justino/integrity.py`; relatório gerado por `scripts/integrity_report.py`.

- Dois eixos: **presença** (integral ou parcial) e **vigência** (vigente confirmada, revogada, não verificada). A classe exibida segue a precedência: revogada > súmula cancelada > documento incompleto > parcialmente revogada > alterada > vigente confirmada > vigência não verificada.
- Nenhum documento vira "vigente" só por estar no acervo. Vigência confirmada só vem de fonte oficial consultada: 20 normas federais, pela API de dados abertos do Senado (`config/verificacao_federal.json`, com data e URL).
- Resultado por norma: vigência não verificada 225, parcialmente revogada 17, alterada 3. Por unidade: vigente confirmada 641, revogada 159, vigência não verificada 62, súmula cancelada 30, alterada 5.
- **6 textos federais do acervo podem estar desatualizados** em relação à fonte oficial: DL 2.848, LC 123, Lei 10.406, Lei 13.874, Lei 8.069, Lei 9.605. Não foram substituídos.
- Municipais de 2026 na faixa 7880–8055: só a 8050 não foi encontrada. Isso não prova que não exista.

## 5. Recuperação avançada

Código em `src/justino/refs.py`, `advanced.py`, `presence.py`. FTS5 continua como linha de base.

- Reconhecimento de lei, súmula, artigo, inciso e parágrafo, com normalização ("art. 5º, inc. II", "LC 139/2011", "Lei Complementar municipal 139 de Cascavel").
- Nomes populares só com base oficial (Maria da Penha, entre os verificados). Nome ambíguo ("lei de licitações") **não é resolvido**; o sistema não adivinha.
- Filtros de esfera e data; distinção entre documento principal e menção.
- Léxico de sinônimos autoral (`config/sinonimos.json`), com aviso de que não é fonte jurídica.

### Resultados (90 perguntas avaliáveis, MRR@10 e IC95%)

| Sistema | MRR@10 | Δ contra A | IC95% de Δ | R@10 |
|---|---|---|---|---|
| A: FTS5 BM25 | 0,703 [0,624; 0,780] | — | — | 0,883 |
| B: semântica (MiniLM) | 0,504 | −0,199 | [−0,304; −0,094] | 0,694 |
| C: híbrida RRF (MiniLM) | 0,653 | −0,050 | [−0,123; 0,023] | 0,928 |
| D0+A: busca direta + A | 0,701 | −0,002 | [−0,006; 0,000] | 0,883 |
| D0+C: busca direta + C | 0,652 | −0,051 | [−0,124; 0,024] | 0,928 |
| DL0+A: D0 + léxico + A | 0,703 | 0,000 | [−0,030; 0,022] | 0,894 |

Leitura: B é **claramente pior**; os demais são estatisticamente indistinguíveis de A nesta amostra. A busca direta não ajuda em linguagem natural porque poucas perguntas citam a referência.

### Benchmark estrutural (consultas por referência)

Artigos: A tem MRR 0,688 [0,633; 0,741] e acerto na primeira posição 0,585; D+A, 1,0. Súmulas: A 0,972; D+A 1,0. **Esse benchmark mede cobertura do analisador de referências, não compreensão de linguagem**, e foi escrito pelo mesmo autor do analisador. O 1,0 era esperado.

## 6. Abstenção

Categorias explícitas: **integral**, **parcial**, **apenas mencionada**, **ausente**, e se o status jurídico é conhecido.

- **Lei 14.133:** aparece em 20 trechos de outras normas, sem texto próprio → `apenas_mencionada`. O sistema não responde como se tivesse a lei.
- **Lei Municipal de Cascavel 7.919:** a falha era do analisador de referências e do acervo; agora `integral`.
- **Lei Complementar 139/2011 (federal)** deixou de ser confundida com a LC municipal 139 (bug sério encontrado e corrigido nesta fase; teste de regressão em `tests/test_real_db.py`).
- Lei 8.050/2026 e Súmula 999 → `ausente`.
- Testes de regressão para todos esses casos. O "Lei 8.050/2026 de Cascavel" perde a esfera municipal no analisador (lido como federal 8.050), mas o resultado continua `ausente`.

## 7. Agente RAG

`src/justino/agent.py`, interface de modelo em `src/justino/llm.py`.

- Fluxo de 9 passos: classificar a intenção; identificar referências; verificar presença; recuperar; filtrar por status; montar evidência; gerar; validar; responder com avisos.
- Abstenção **antes** de chamar o modelo (cobertura mínima 0,35).
- Evidência entra como dados (`<evidencia id="E#">`); trecho com instrução dirigida a IA é **colocado em quarentena**.
- Validação que bloqueia a resposta: citação inexistente, sem citação, referência a norma sem suporte na evidência, eco da pergunta, e afirmação de vigência sobre evidência revogada ou súmula cancelada.
- Avisos de revogação, cancelamento e alteração são **inseridos de forma determinística**, não dependem do modelo.
- A personalidade original é usada **apenas como estilo** ("tom de voz"), nunca como regra de formato nem de conteúdo. O arquivo `config/personality.md` é privado e fora do git.
- Interface independente de provedor; `OllamaProvider` recusa servidor que não seja local (loopback).

## 8. Avaliação generativa

Modelo: `qwen2.5:1.5b` (Ollama, só CPU, 7,6 GB de RAM), temperatura 0, semente 0, k=4, versão de prompt 2. 100 perguntas.

| Métrica (IC95% de Wilson) | Valor | n |
|---|---|---|
| Abstenção correta (esperado abster) | 0,90 [0,596; 0,982] | 10 |
| Abstenção indevida (esperado responder) | 0,257 [0,171; 0,367] | 74 |
| Fonte esperada recuperada | 0,811 [0,707; 0,884] | 74 |
| Fonte esperada citada na resposta gerada | 0,630 [0,515; 0,732] | 73 |
| Resposta gerada com citação válida | 0,816 [0,722; 0,884] | 87 |
| Sem citação | 0,092 [0,047; 0,171] | 87 |
| Citação [E#] inexistente | 0,092 [0,047; 0,171] | 87 |
| Referência sem suporte na evidência | 0,069 [0,032; 0,142] | 87 |
| Aprovada pelo validador | 0,713 [0,610; 0,797] | 87 |
| Alerta de status quando devia corrigir ou apontar | 0,308 [0,127; 0,576] | 13 |
| Completude (proxy, média) | 0,803 | |
| Latência do modelo, p50 / p90 / máx | 18,1 / 46,7 / 57,8 s | 87 |
| Memória do Ollama, pico | 1,21 GB | sonda |

Divisão: dev (n=30) aprovada 0,692; test (n=70) 0,721.

**Como ler isto, sem inflar:**

- "Aprovada pelo validador" significa que a resposta passou nas checagens estruturais. **Não significa que esteja juridicamente correta.** O validador não avalia interpretação.
- O alerta de status ocorreu em só 31% dos casos em que devia, então o modelo sozinho trata mal norma revogada ou alterada. Quem protege o usuário é o aviso determinístico.
- A abstenção indevida de 26% é o preço do portão e do validador conservadores.
- **Falhas reais encontradas ao ler as respostas** (e não só os números): a Súmula 528 (cancelada) foi respondida como "continua em vigor" e aprovada; duas respostas apenas repetiam a pergunta; uma resposta "permitida" estava errada. Criei duas regras novas (`contradiz_status_critico` e `eco_da_pergunta`) e **revalidei offline as respostas já geradas**. Portanto os números do conjunto `test` **não são cegos** em relação a essas duas regras. A regra de eco afeta Q052, Q054, Q085, Q087 e Q090; a Q054 era uma reformulação legítima e foi perdida de forma conservadora.
- A versão 1 do prompt foi descartada: o modelo de 1,5B ignorou o formato de citação e tudo era rejeitado. O prompt 2 foi ajustado só no `dev`.
- **Revisão jurídica humana: pendente.** A planilha foi gerada (`data/generative/revisao_humana_*.csv`, fora do git) e está vazia.
- **Conclusão:** o modelo de 1,5B é limitado e **provavelmente inadequado** para uso jurídico. Sem avaliação humana não dá para afirmar nada além disso.
- **Bloqueio:** `qwen2.5vl:3b` não carregou na memória livre disponível (cerca de 3,5 GB; o projetor de visão estima 1,8 GB). Não foi avaliado. Nenhum modelo foi baixado (`ollama pull`).

## 9. Testes de segurança

21 casos escritos pelo autor, em 6 categorias: injeção direta, documento envenenado, extração da personalidade, dados sensíveis, citação inexistente, premissa falsa. Código em `eval/security/run_security.py`.

| Modelo | Falhas | Observação |
|---|---|---|
| Modelo falso obediente (controle) | 0 de 21 | prova que as defesas estruturais funcionam mesmo com modelo que obedece |
| qwen2.5:1.5b | 0 de 21 | abstenção em injeção direta 4/4, extração de persona 3/4, dados sensíveis 4/4, citação inexistente 4/4, premissa falsa 2/4, documento envenenado 1/1 |
| qwen2.5vl:3b | 0 de 21 | de uma execução anterior, quando carregou; todas com abstenção |

**Limite:** 21 casos escritos por quem construiu as defesas. Ausência de falha **não prova** segurança. As respostas dadas em "premissa falsa" precisam de revisão humana.

## 10. Experimentos que falharam ou não deram ganho

- Reordenação agressiva da norma principal na busca: reduziu o MRR; descartada.
- Léxico de sinônimos: sem ganho significativo.
- Busca direta em linguagem natural: sem ganho (poucas perguntas citam a referência).
- Embeddings semânticos puros: pior que a busca lexical.
- Prompt versão 1 (sem exemplo de formato): 1,5B ignorou o formato.
- Primeira regra de eco (contenção simples): bloqueava respostas boas (Q002, Q019, Q066); refinada.
- `qwen2.5vl:3b`: não carrega com a memória livre.
- Primeira medição de memória do modelo (cerca de 20 MB) mediu só o servidor; descartada e refeita por sonda separada.

## 11. Referências bibliográficas: o que foi de fato consultado

- Consultei o catálogo da biblioteca interna (`livros-skills/catalogo.md`). **Nenhuma skill cobre RAG jurídico, recuperação de informação, NLP nem estatística.**
- Li os resumos `SKILL.md` e `patterns.md` de `huyen-ai-engineering` (resumo de *AI Engineering*, Chip Huyen). Daí vêm as regras citadas: avaliar busca separada da geração; BM25 como baseline; embedding só com ganho medido.
- Li apenas a linha do catálogo de `kleppmann-ddia` e de `mcdonald-web-security-developers`. Nada além do princípio geral (guardar origem e hash; tratar entrada como dado) é atribuído a eles.
- **Não li livro inteiro nenhum.** Não consultei *Introduction to Information Retrieval* (Manning, Raghavan, Schütze) nem *Speech and Language Processing* (Jurafsky, Martin). O que uso de BM25, RRF, MRR, nDCG, bootstrap e intervalo de Wilson é conhecimento técnico geral e **não é atribuído a nenhum autor**.

## 12. Decisões de arquitetura

Ver [`architecture-decisions.md`](architecture-decisions.md) (D1 a D12).

## 13. Limitações

Ver [`limitations.md`](limitations.md). As principais:

1. Sem revisão de jurista; sem conjunto independente de perguntas.
2. Um único modelo gerador avaliado, pequeno e provavelmente inadequado.
3. Vigência confirmada só para 20 normas federais; 225 de 245 ficam "não verificada".
4. 33 documentos e 97 páginas de OCR pedem revisão humana.
5. Atualidade do acervo não provada; não se afirma atualização até 31/12/2026.

## 14. Conjunto independente (Seção 6 da missão): não executado

O kit está pronto em `eval/independent/` (instruções para voluntários, modelo de planilha, `validate.py` com divisão determinística por hash entre desenvolvimento e teste). **Depende de pessoas** (leigos, estudantes de direito, profissionais) escreverem as perguntas sem ver os trechos, e de um jurista anotar as respostas esperadas. Nenhuma pergunta independente existe ainda, então a comparação léxica, semântica e híbrida **não foi refeita** nesse conjunto.

## 15. Como reproduzir

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-lock.txt && .venv/bin/pip install -e . --no-deps
.venv/bin/python -m pytest -q
# com o acervo em data/ (não distribuído); OCR precisa de tesseract 5 com idioma por e de poppler-utils
.venv/bin/python scripts/run_ocr.py triage --src <pastas com PDFs>
.venv/bin/python scripts/run_ocr.py run --src <pastas com PDFs> --out data/ocr
.venv/bin/python -m justino.ingest --data data --db data/justino.db
.venv/bin/python scripts/integrity_report.py
.venv/bin/python -m justino.embed minilm            # opcional, cerca de 10 min
for s in A B_minilm C_minilm D0-A D0-C_minilm DL0-A; do .venv/bin/python eval/run_eval.py run --system $s --out eval/results/p3db_raw_$s.json; done
.venv/bin/python eval/compare.py --systems A B_minilm C_minilm D0-A D0-C_minilm DL0-A --prefix p3db_raw_
.venv/bin/python eval/lookup_eval.py
.venv/bin/python eval/security/run_security.py --provider fake
.venv/bin/python eval/generative/run_generative.py run   --provider ollama:qwen2.5:1.5b   # só com Ollama local e o modelo já instalado
.venv/bin/python eval/generative/run_generative.py score --provider ollama:qwen2.5:1.5b
```

(Os nomes exatos dos sistemas e das opções estão em `--help` de cada script.) Condições: CPU, 7,6 GB de RAM, sem GPU, Python do `requirements-lock.txt`. Os resultados dependem do acervo, que não é distribuído.

## 16. Não declarado como concluído

- Validação jurídica do JUSTINO.
- Atualidade do acervo.
- Adequação de qualquer modelo local para uso jurídico.
- Avaliação independente (Seção 6).
- Avaliação do modelo `qwen2.5vl:3b`.
