# Relatório da Fase 4: interface e experiência do usuário

Data: 21/12/2026. Escopo: uso **local** (127.0.0.1). Nenhum deploy público. Arquitetura proposta: [`phase4-architecture.md`](phase4-architecture.md).

## 1. Resumo

- Existe agora uma interface web (`web/`, Next.js + TypeScript) ligada à API real (`src/justino/api.py` 0.4.0), que usa o mesmo motor de recuperação e o mesmo agente da Fase 3.
- **O projeto continua experimental e não validado juridicamente.** A etapa 3.3 (avaliação independente com jurista) **continua pendente** e não é substituída por nada desta fase.
- O modelo de linguagem local (`qwen2.5:1.5b`) **pouco ajuda**: nas perguntas de teste da Fase 4 o validador descartou as respostas e a interface mostrou só os trechos. O modo "só trechos" é o que funciona melhor hoje.

## 2. O que foi entregue

| Critério de aceite | Estado | Como foi verificado |
|---|---|---|
| Interface ligada ao backend real | Atendido | Navegador real contra uvicorn + `next start`; sem respostas simuladas |
| Consultas funcionando | Atendido | Modo trechos (rápido) e modo IA (30,6 s medidos) no navegador |
| Referências rastreáveis | Atendido | Cada citação `[E#]` e cada referência leva a `/unidade/[id]` ou `/norma/[id]`; trecho literal; link oficial só quando existe no acervo |
| Tratamento de erro | Atendido | Backend fora (502), tempo esgotado (504), ocupado (429), 404 real, entrada inválida; testes de proxy e de componente |
| Testes de integração | Atendido | Python: 125 testes (16 novos de API, 3 de regressão do agente). Web: 46 testes (vitest, `fetch` simulado nos componentes); contagem da Fase 4, antes da publicação controlada |
| Navegação responsiva | Atendido (inspeção) | Capturas em 1905 px e 390 px das páginas principais |
| Documentação reproduzível | Atendido | README, `scripts/run_local.sh`, `web/.env.example` |
| Auditoria de segurança antes do push | Atendido (ver 6) | `scripts/audit_repo.py`, `npm audit` (0 vulnerabilidades), revisão dos cabeçalhos e do proxy |

Telas: perguntar (`/`), pesquisa direta (`/pesquisa`), dispositivo (`/unidade/[id]`), norma (`/norma/[id]`), histórico, sobre e limites, diagnóstico. Recursos: filtro por esfera, status normativo, avisos (revogada, alterada, vigência não verificada, súmula cancelada, documento incompleto, texto desatualizado), abstenção por categoria, feedback, histórico no navegador (pausar, apagar um, apagar tudo).

## 3. Achados do backend (auditoria antes de implementar)

Doze achados, detalhados em `phase4-architecture.md`. Os mais importantes: a API **quebrava com requisições simultâneas** (A1, corrigido e testado com 40 chamadas em 8 threads), o agente RAG **não estava exposto** (A3), a busca antiga não usava a busca direta por referência (A2), e não havia verificação de `Host`/`Origin` (A7).

## 4. Falhas reais encontradas no teste com o modelo

Honestidade sobre o que o modelo de 1,5B fez ao ser exposto pela interface:

1. **Copiou o exemplo de formato do prompt** ("A Lei X dispõe sobre Y. [E1]...") e o validador anterior **o aprovou**. Regra nova: `copia_do_exemplo`.
2. Na pergunta "Súmula 528 do STJ", **respondeu com o conteúdo da Súmula 422** citando-a como evidência. Regras novas: `nao_cita_unidade_pedida` e `citacao_sem_apoio_na_evidencia` (cada frase precisa se apoiar no trecho que cita).
3. Depois das regras, repeti duas perguntas contra o modelo real: "Súmula 528 do STJ" (descartada: citações [E1] e [E2] sem apoio nas frases; [E5] e [E6] inexistentes) e "art. 5º, inciso X, da CF" (descartada: não citou o dispositivo pedido). Na interface, "art. 5º da CF" também foi descartada (30,6 s). A interface mostrou os trechos recuperados, em que o dispositivo certo aparece como primeiro resultado.

Limites desse achado: são poucas perguntas (3 a 5), escolhidas por mim. **Não é uma avaliação**; mostra que as regras funcionam como fail-closed e que o modelo atual raramente produz resposta aproveitável. As regras novas são de forma e foram criadas **depois** de ver as falhas.

**As métricas da Fase 3 (71,3% de aprovação, 25,7% de abstenção indevida) não foram refeitas com as regras novas** e valem para o validador anterior. A repetição exigiria rodar de novo as 100 perguntas com o modelo (cerca de 30 a 60 minutos de CPU) e mover os arquivos de resultado anteriores; não foi feita.

## 5. Princípios de design: o que foi e o que não foi consultado

Consultei só os **resumos** (`SKILL.md` e `patterns.md`) das skills `dont-make-me-think`, `refactoring-ui` e `mcdonald-web-security-developers`. **Não li os livros** e não atribuo a eles nada além do que esses resumos dizem. Detalhes e a tabela de aplicação em `phase4-architecture.md`, seção 3.

- `dont-make-me-think`: cabeçalho com marca, navegação e página atual; campo de pergunta como elemento principal; convenções de formulário.
- `refactoring-ui`: variáveis de espaço, tipo e cor definidas uma vez; cor só com função (status, sempre com ícone e texto); resposta em destaque, metadados em cinza.
- `mcdonald-web-security-developers`: texto de entrada e de saída tratado como dado, sem `innerHTML`; cabeçalhos; lista de caminhos permitidos; erros genéricos; `npm audit`.

Nenhuma skill cobre UX jurídica, acessibilidade (WCAG), Next.js ou CORS. Contraste (calculado em teste, mínimo 4,5:1), foco visível, semântica e alvos de toque seguem práticas gerais de acessibilidade, verificadas por teste e inspeção, não por auditoria de especialista.

## 6. Segurança

- Local apenas (127.0.0.1). API com lista de hosts, recusa de `POST` com `Origin` estranho, cabeçalhos `nosniff`, `no-store`, `no-referrer`; envelope de erro sem detalhe interno; consultas em corpo `POST` e uvicorn com `--no-access-log`.
- Proxy do Next.js: só caminhos da lista (`/api/search` legado retorna 404), corpo máximo de 8 KB, tempo limite, checagem de origem.
- Navegador: CSP, `X-Frame-Options: DENY`, `Permissions-Policy`, sem recursos externos, telemetria do Next.js desligada. Limitação: o CSP estático permite scripts inline (decisão D22).
- A persona nunca sai da API (teste dedicado); `config/personality.md` e `data/` continuam fora do git.
- `npm audit`: 0 vulnerabilidades. **Não foi um teste de intrusão.**
- O feedback grava o texto da pergunta só com consentimento explícito por envio; fica em `data/feedback.db`, fora do git.

## 7. O que NÃO foi feito ou não está provado

- Avaliação independente (3.3): pendente, depende de voluntários e jurista. Nenhuma pergunta sintética a substitui.
- Nenhuma validação jurídica das respostas, das fontes ou dos avisos.
- Acervo com atualidade não provada; não se afirma cobertura até 31/12/2026.
- Sem teste automatizado de ponta a ponta com navegador real e sem teste com leitor de tela; a verificação visual foi manual (1905 px e 390 px).
- Sem teste de carga; uma máquina só (7,6 GB de RAM, CPU).
- Sem testes com usuários reais; a próxima etapa possível são testes supervisionados, que dependem do que o responsável decidir.

## 8. Reprodução

```bash
scripts/run_local.sh          # http://127.0.0.1:3210
.venv/bin/python -m pytest -q
cd web && npm ci && npm run typecheck && npm test && npm audit
.venv/bin/python scripts/audit_repo.py
```
