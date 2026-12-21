# JUSTINO no ar sem gastar: versão "só trechos"

Versão publicada **para poucas pessoas convidadas**, com custo zero. Ela só mostra trechos literais do acervo, cada um com a fonte. **Não há IA escrevendo respostas** e **não há validação jurídica**.

```
celular/PC ──► Vercel (web/, Next.js) ──► API FastAPI (Render, Docker) ──► justino.db (somente leitura, fora do GitHub)
              cookie httpOnly com o código   confere o código, limita por minuto, JUSTINO_LLM=none
```

## Opção em uso hoje: Vercel (interface e API)

A versão no ar usa dois projetos na Vercel (plano gratuito, só uso não comercial), em vez de Render:

| Projeto | Conteúdo | Variáveis |
|---|---|---|
| interface | pasta `web/` | `JUSTINO_BACKEND_URL` (endereço https da API), `NEXT_PUBLIC_JUSTINO_PUBLICO=1` |
| API | pasta montada fora do repositório: `app.py`, `vercel.json`, `requirements.txt`, `src/`, os 2 JSON de `config/` e o `justino.db` | `JUSTINO_ACCESS_CODES`, `JUSTINO_ALLOWED_HOSTS` |

- O `app.py` força `JUSTINO_PRODUCAO=1` e `JUSTINO_LLM=none`. O banco vai **dentro do pacote da API**, só para leitura: não há download ao ligar, então `JUSTINO_DB_URL`, `JUSTINO_DB_TOKEN` e `JUSTINO_DB_SHA256` não são usados.
- Para atualizar: exportar a tag nova para a pasta de publicação, rodar `scripts/pre_release.py` no repositório, testar localmente, ter a aprovação do responsável e publicar **a API primeiro**, depois a interface.
- O limite por minuto conta por instância, então na Vercel é mais frouxo que o configurado.
- A pasta de publicação e o banco nunca vão para o GitHub.

As seções abaixo sobre Render e download do banco descrevem a alternativa com Docker, que continua no código.

## O que mudou no código (branch `deploy-gratis`; o uso local não muda)

| Pedido | Como ficou |
|---|---|
| Código de acesso | `JUSTINO_ACCESS_CODES` (lista separada por vírgula) na **API**: toda rota, menos `/health`, exige o cabeçalho `X-Justino-Codigo`. Sem código e código errado dão a **mesma** resposta (401). Comparação em tempo constante. Na interface, a tela `/acesso` valida o código na API e o guarda em cookie `httpOnly`, `SameSite=Strict`, `Secure` (30 dias). Sem cookie, nenhuma página abre. |
| Só trechos travado | `JUSTINO_PRODUCAO=1` ignora `JUSTINO_LLM` (sempre sem modelo) e responde sempre em modo trechos, mesmo se pedirem o modo agente. A interface não mostra a opção de IA. |
| Limite por minuto | Por código, janela de 60 s: 20 pedidos de busca/pergunta e 120 de leitura (padrões em produção; `JUSTINO_LIMITE_CARO`, `JUSTINO_LIMITE_GERAL`). Acima disso: **429** com `Retry-After`. Tentativas com código errado: 10 por minuto no total (`JUSTINO_LIMITE_FALHAS`), depois 429. Em memória, sem banco. |
| Hosts permitidos | Em produção só vale `JUSTINO_ALLOWED_HOSTS` (o endereço **da própria API**, não o da Vercel: o servidor da Vercel fala com a API, e o navegador nunca). `localhost` deixa de valer. |
| Aviso legal | Faixa fixa no topo de todas as páginas, na tela de acesso e em `/sobre`: experimental, sem validação jurídica, não substitui advogado, vigência conferida só para 20 normas federais (as outras 225: "não verificada"). Nada foi retirado. |
| `/diagnostico` | Responde 404 na versão publicada e some do menu. |
| Sem pergunta nos logs | A pergunta vai no corpo do POST (nunca na URL); `uvicorn --no-access-log --log-level warning`; teste automático confirma que o texto não aparece nos logs. |

## Variáveis (nunca no código nem no git)

**API (Render):** `JUSTINO_ACCESS_CODES`, `JUSTINO_ALLOWED_HOSTS` (ex.: `justino-api.onrender.com`), `JUSTINO_DB_URL` (endereço privado do banco, https), `JUSTINO_DB_TOKEN` (token só de leitura), `JUSTINO_DB_SHA256` (obrigatório: em produção a API não sobe sem conferir o hash). Já definidas na imagem: `JUSTINO_PRODUCAO=1`, `JUSTINO_LLM=none`.

**Vercel (projeto com pasta raiz `web/`):** `JUSTINO_BACKEND_URL` (endereço https da API), `NEXT_PUBLIC_JUSTINO_PUBLICO=1` (vale no build: ligue **antes** do primeiro deploy).

## Banco do acervo

Fica **fora do GitHub e fora da imagem**. A API baixa o arquivo ao ligar (`deploy/baixar_banco.py`): só https, o token vai apenas ao endereço original (nunca a outro servidor após redirecionamento), confere SHA-256 e `quick_check`, e falha fechado (sem banco, não sobe). Arquivo de publicação: gerado com `VACUUM INTO` a partir do banco local, sem WAL, 32 MB, somente leitura. Onde guardá-lo: repositório **privado** de dados na Hugging Face (conta gratuita), com um token de leitura. Os planos gratuitos apagam o disco quando a API dorme; por isso o banco é baixado a cada despertar (poucos segundos).

## Limites que ficam como estão

- Plano gratuito da API dorme após ~15 min sem uso e leva cerca de 1 min para acordar (fonte: documentação da Render). O primeiro acesso demora; a interface avisa.
- Busca só por palavras (sem embeddings): MRR@10 de 0,703 em 90 perguntas (0,674 em dev, 0,715 em test) escritas pelo desenvolvedor, sem revisão jurídica. Pode não achar o trecho certo.
- O acervo **não** é declarado atualizado e a vigência é "não verificada" para 225 das 245 normas.
- Não há formulário de comentários na versão publicada: o disco da API é temporário e apaga tudo no reinício.
- Fora da versão publicada: modelo de linguagem, validação jurídica, atualização do acervo, painel de diagnóstico.
- Gastar só faz sentido depois de uso real; o primeiro gasto seria um servidor sempre ligado.
