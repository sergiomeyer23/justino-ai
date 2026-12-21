# Fase 4: interface web (auditoria da API e arquitetura)

> Este documento é a proposta feita **antes** de implementar. O que foi de fato construído, medido e o que falhou está em [`phase4-report.md`](phase4-report.md). Diferenças: a porta da interface é 3210 (a 3000 estava ocupada por outro processo), e o backend ganhou três regras novas no validador depois de testes com o modelo real.

Data: 21/12/2026. Escopo: uso **local**, em `127.0.0.1`. Nenhum deploy público.

## 1. Auditoria dos endpoints existentes (antes da Fase 4)

Auditoria feita sobre `src/justino/api.py` (0.3.0) com o banco real, incluindo um teste de concorrência.

| # | Gravidade | Achado | Evidência | Decisão |
|---|---|---|---|---|
| A1 | Alta | **A API quebra com requisições simultâneas** (HTTP 500). A conexão SQLite é criada em uma thread e usada em outras | 40 chamadas a `/search` com 8 threads: `sqlite3.ProgrammingError: SQLite objects created in a thread...` | Estado por thread (cada thread abre a sua conexão somente leitura) |
| A2 | Alta | `/search` usa só a busca lexical pura e **não usa a busca direta por referência** da Fase 3. "art. 5 da Constituição" devolve a Constituição do Paraná e a CLT | chamada real a `/search` | Busca da interface passa por `Directed` (o mesmo motor do agente) |
| A3 | Alta | **O agente RAG não está exposto.** `/answer` é a resposta extrativa antiga, com trecho cortado em 700 caracteres | leitura do código | Novo `POST /api/perguntar` com modo `agente` e modo `trechos` |
| A4 | Média | Não há como abrir uma unidade ou norma: **referência não rastreável** | `/unidade/...` dá 404 | `GET /api/unidade/{id}` e `GET /api/norma/{id}` |
| A5 | Média | O campo `situacao` da busca é o marcador antigo (`vigente_sem_marca`), que **pode ser lido como "vigente"** | resposta de `/search` | Interface mostra só a classe de integridade da Fase 3 (nada é "vigente" por estar no acervo) |
| A6 | Média | Sem filtro de jurisdição na API, embora `Directed` suporte `esferas` | leitura do código | Parâmetro `esferas` validado |
| A7 | Média | Sem verificação de `Host` nem de `Origin`: um site aberto no navegador pode tentar falar com a API local (DNS rebinding) | leitura do código | Lista de hosts permitidos; POST com `Origin` estranho é recusado |
| A8 | Média | Chamada ao modelo leva de 18 s (mediana) a 58 s e **não há limite de concorrência**: duas consultas ao mesmo tempo disputam CPU e 1,2 GB de memória | `generative_*.json` | Uma geração por vez; a segunda recebe 429 "ocupado" |
| A9 | Baixa | **Consultas na URL** (`GET /answer?q=...`) vão para o log de acesso | uvicorn registra a URL | Consultas novas vão em corpo `POST`; scripts sobem o uvicorn com `--no-access-log` |
| A10 | Baixa | Erros não têm formato único; exceção não tratada devolve texto cru | leitura do código | Envelope `{"erro": {"codigo", "mensagem"}}`, sem detalhe interno |
| A11 | Baixa | Sem endpoint de diagnóstico e sem feedback | leitura do código | `GET /api/status`, `POST /api/feedback` |
| A12 | Info | O modo `debug` do agente devolve a resposta bruta do modelo | `agent.py` | Só com `JUSTINO_DEBUG=1`; a persona nunca sai da API (teste dedicado) |

Os endpoints antigos (`/health`, `/search`, `/answer`) continuam, marcados como legado, passando a usar o mesmo estado seguro por thread.

## 2. Arquitetura

```mermaid
flowchart LR
  B[Navegador<br/>127.0.0.1:3210] -->|mesma origem| N[Next.js<br/>páginas + /api proxy]
  N -->|só caminhos permitidos<br/>127.0.0.1:8000| F[FastAPI<br/>justino.api]
  F --> D[Directed + FTS5<br/>SQLite somente leitura]
  F --> A[Agente RAG<br/>validador + abstenção]
  A -->|loopback| O[Ollama local<br/>qwen2.5:1.5b]
  F --> K[(feedback.db<br/>local, fora do git)]
  B --> H[(localStorage<br/>histórico no navegador)]
```

Decisões:

1. **FastAPI continua sendo o único dono do acervo.** O frontend não lê o banco, não importa código Python e não conhece o caminho do banco.
2. **Proxy no Next.js (Route Handler com lista de caminhos permitidos)**, em vez de CORS. O navegador só fala com a própria origem; o FastAPI não precisa aceitar origens de navegador. O proxy tem tempo limite de 190 s (o modelo local é lento), limite de tamanho do corpo e erro claro quando o backend está fora do ar.
3. **Histórico fica no navegador** (`localStorage`), com apagar um item, apagar tudo e pausar a gravação. O servidor não guarda histórico.
4. **Feedback fica em um SQLite local separado** (`data/feedback.db`, ignorado pelo git), nunca no banco do acervo, que é aberto como somente leitura.
5. **Nenhuma resposta simulada.** Se o modelo local não estiver disponível, a interface diz isso e oferece o modo "só trechos do acervo", que é real (recuperação, sem geração). Os testes automatizados usam um provedor falso apenas como ferramenta de teste, nunca no aplicativo.
6. **Sem indicador de confiança.** Nenhuma metodologia validada existe; a interface mostra fatos verificáveis (norma, dispositivo, classe de integridade, data da verificação), não pontuação.
7. **Sem CDN, sem fonte externa, sem telemetria** (telemetria do Next.js desligada). Pilhas de fontes do sistema.

### Telas

| Rota | Função |
|---|---|
| `/` | Conversa com o JUSTINO: pergunta, filtro de jurisdição, resposta, fontes, aviso de abstenção, feedback |
| `/pesquisa` | Pesquisa direta no acervo (sem modelo): referência identificada, presença no acervo, resultados com status |
| `/unidade/[id]` | Texto integral de um dispositivo ou súmula, norma, status, avisos, data da coleta |
| `/norma/[id]` | Dados da norma, presença, vigência, dispositivos |
| `/historico` | Consultas anteriores guardadas no navegador |
| `/sobre` | O que é, limites, acervo, legenda de status, privacidade |
| `/diagnostico` | Painel técnico para desenvolvimento |

Um aviso fixo no topo de **todas** as páginas diz que o JUSTINO é experimental, ainda não validado juridicamente e não substitui advogado habilitado.

### Contrato da API nova (`/api`)

| Método e caminho | Entrada | Saída (resumo) |
|---|---|---|
| `GET /api/status` | | versão, contagens do acervo, datas de coleta, modelo configurado e disponível, modo debug |
| `POST /api/perguntar` | `pergunta`, `esferas?`, `modo?` (`agente` ou `trechos`) | `abstem`, `motivo_abstencao`, `resposta`, `avisos_estruturados`, `fontes[]`, `referencias[]`, `validacao`, `modelo`, `latencia_s` |
| `POST /api/busca` | `q`, `esferas?`, `k?` | `referencias[]`, `motivo_abstencao?`, `explicacao`, `resultados[]` |
| `GET /api/unidade/{id}` | | texto integral, norma, status, avisos, vizinhos |
| `GET /api/norma/{id}` | | metadados, presença, vigência, classe, dispositivos |
| `POST /api/feedback` | `avaliacao`, `comentario?`, contexto da consulta | `ok` |

Cada fonte devolvida traz `unit_id` (rastreável), norma, dispositivo, trecho **literal**, classe de integridade, avisos e data da verificação.

## 3. Princípios de design e o que de fato foi consultado

Consultei os arquivos `SKILL.md` e `patterns.md` das skills `dont-make-me-think`, `refactoring-ui` e `mcdonald-web-security-developers` da biblioteca interna. **São resumos, não os livros.** Os capítulos e o livro original não foram lidos. Só uso o que esses resumos dizem:

| Skill | O que o resumo diz | Como foi aplicado |
|---|---|---|
| `dont-make-me-think` | A pessoa escaneia em vez de ler; convenções são amigas; área clara, clicável óbvio, ruído baixo. Padrão "trunk test": nome do site, página atual, navegação, busca e caminho de volta visíveis | Cabeçalho fixo com marca, navegação e página atual marcada; campo de pergunta como elemento principal; convenções de formulário e lista |
| `refactoring-ui` | Hierarquia por tamanho, cor e contraste; sistema de espaçamento, tipo e cor definido antes das telas; enfatizar des-enfatizando o resto; começar em cinza, a cor entra com função | Variáveis de design (escala de espaço, tipo e cor) definidas uma vez; cor só com função (status); resposta em destaque, metadados em cinza |
| `mcdonald-web-security-developers` (padrões 5, 9, 10, 12, 23-25, 28, 31, 33) | Tratar entrada como dado; escapar saída e evitar `dangerouslySetInnerHTML`; CSP; GET sem efeito; negar por padrão; testar a negação; não vazar detalhes de erro; `npm audit`; segredos fora do Git | Texto do acervo e do modelo sempre renderizado como texto; sem `innerHTML`; CSP e cabeçalhos; POST para mudar estado; lista de caminhos permitidos no proxy; erros genéricos; `npm audit` na auditoria |

A skill de segurança diz expressamente que **não cobre** CORS, SPA/Next.js nem cadeia de suprimentos moderna; essas partes seguem o princípio geral e foram conferidas por teste, não por citação.

**Nenhuma skill cobre UX de ferramenta jurídica, acessibilidade (WCAG) nem Next.js.** Contraste, foco por teclado e semântica seguem práticas gerais de acessibilidade e são verificados por teste e inspeção; não atribuo isso a nenhum dos livros.

## 4. Paleta e acessibilidade

| Papel | Valor | Uso |
|---|---|---|
| Azul-marinho | `#0B1F3A` | cabeçalho, texto principal, botões |
| Marinho claro | `#1C3558` | hover, bordas fortes |
| Dourado discreto | `#B8935A` | filete e detalhes sobre marinho (nunca texto sobre branco) |
| Dourado escuro | `#7A5A1E` | texto dourado sobre branco |
| Branco | `#FFFFFF` | fundo; `#F5F6F8` para áreas secundárias |
| Status | vermelho `#9B1C1C`, âmbar `#8A5A00`, verde `#1E6B3A`, cinza `#5B6575` | sempre com ícone e texto, nunca só cor |

Os contrastes são calculados e testados em código (relação mínima 4,5:1 para texto). Foco visível, navegação completa por teclado, alvos de toque de 44 px, `prefers-reduced-motion` respeitado, sem animações decorativas.

## 5. Fora de escopo e limites

- Sem login, sem multiusuário, sem deploy público, sem envio de dados a terceiros.
- Sem indicador de confiança, sem "nota" da resposta.
- A resposta gerada é de um modelo de 1,5 bilhão de parâmetros, **provavelmente inadequado para uso jurídico** (Fase 3). A interface não o apresenta como confiável.
- A avaliação independente (etapa 3.3) continua pendente; não é substituída por nada desta fase.
