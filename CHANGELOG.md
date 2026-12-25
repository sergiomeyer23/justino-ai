# Histórico de versões

> **Projeto experimental, sem validação jurídica.** O JUSTINO não substitui um advogado. Nenhuma versão abaixo teve as respostas, as fontes ou os avisos revisados por profissional do Direito, e a avaliação independente (etapa 3.3) continua pendente. O número começa com `0.` justamente por isso.

Como o número sobe: [`docs/lancar-versao.md`](docs/lancar-versao.md). O acervo, os bancos e os vetores não fazem parte de nenhuma versão: não estão no repositório.

## [0.8.0] - 25/12/2026

Ampliação do acervo jurídico a partir de fonte oficial pública.

- Catálogo prioritário federal (`config/acervo_fontes.json`): 86 normas — códigos e leis do cotidiano (consumidor, trabalho, família, previdência, trânsito, tributário, penal), incluindo as lacunas da auditoria (Lei 14.133, 11.101, 8.429 e Código Eleitoral).
- Coletor `scripts/coletar_acervo.py`: baixa do normas.leg.br (Congresso Nacional) pela API pública e URN Lex, preferindo a Compilação Monovigente (texto vigente), com pausa entre pedidos, retomada e manifesto de proveniência (URN, versão do texto, licença da fonte, SHA-256, artigos reconhecidos). O Planalto derruba cliente automatizado, por isso não é a fonte da coleta.
- Coleta executada em 25/12/2026 fora do repositório (`data/`, não versionado): 86 normas, 13.008 artigos reconhecidos, 9,4 milhões de caracteres. Lei do Cheque veio em texto antigo com artigos não reconhecidos pelo contador; ingestão e medição de busca são a etapa seguinte.
- [`docs/plano-acervo.md`](docs/plano-acervo.md): fontes, volumes, licenças e o ciclo treino/retreino. CNJ DataJud fica fora do produto comercial (termo de uso veda exploração comercial); processo de terceiro e segredo de justiça nunca entram.

## [0.7.1] - 25/12/2026

Troca de licença, por decisão do dono: o JUSTINO é produto dele.

- Da 0.7.1 em diante, o código original vale sob a licença de uso não comercial do `LICENSE`: estudo e uso pessoal liberados; uso comercial (vender, SaaS, embutir em produto pago, prestar serviço remunerado) é exclusivo de Sérgio Gabriel Meyer Camargo, salvo autorização prévia e por escrito dele. Nome e marca também ficam reservados.
- Versões até a 0.7.0 foram publicadas sob Apache-2.0 e continuam sob ela para quem as obteve na época; a troca vale para frente.
- Bibliotecas, modelos e acervo de terceiros seguem as licenças dos respectivos titulares, sem alteração.

## [0.7.0] - 25/12/2026

Personalidade que ensina e caminho de treino próprio. Ter a versão no código não quer dizer que ela esteja no ar.

- Personalidade pública do JUSTINO no produto (`src/justino/persona.py`): resposta direta primeiro, porquê com citação, exemplo do dia a dia, próximo passo prático e abstenção sem evidência. Vai para modelo local e externo; a persona privada continua só na máquina do dono.
- Treino é de comportamento, não de decorar leis: dataset de exemplos revisados no formato da produção, com validador duro (`src/justino/treino.py`) — licença que permita uso comercial, citação dentro das evidências e nenhum dado pessoal/processual de gente real. Um exemplo inválido reprova o lote.
- `scripts/treino_lora.py`: treino LoRA onde houver GPU, recusando modelo-base com licença research/non-commercial e gerando manifesto com hashes e licenças. Nenhum modelo foi treinado nesta versão (sem GPU nem exemplos revisados em quantidade).
- [`docs/treinamento-personalidade.md`](docs/treinamento-personalidade.md) explica o desenho e registra a decisão do dono sobre a licença do código (resolvida na 0.7.1: uso comercial exclusivo dele).

## [0.6.0] - 25/12/2026

Modelo externo opcional (desligado por padrão). Ter a versão no código não quer dizer que ela esteja no ar.

- Novo provedor `externo:<modelo>` (API compatível com OpenAI, HTTPS obrigatório, chave só em variável de ambiente), ligado apenas com `JUSTINO_LLM_BASE_URL`, `JUSTINO_LLM_API_KEY` e `JUSTINO_LLM_EXTERNO_ACEITE=1`. Sem isso, nada muda: local continua Ollama/só-trechos e a versão publicada continua só-trechos.
- Antes de sair, a pergunta passa pela limpeza de identificadores (`src/justino/privacidade.py`): CPF/CNPJ com dígito verificador conferido, e-mail, telefone, CEP, RG, processo (CNJ) e nome rotulado viram marcadores. Na incerteza (número suspeito), o modelo externo não é chamado e o sistema se abstém com o motivo.
- A persona privada nunca vai para o provedor externo; os trechos citados também são limpos.
- Quem pergunta precisa aceitar explicitamente (tela e API `aceite_externo`), com aviso de que o provedor pode usar o texto para treinar modelos. Detalhes e limites em [`docs/modelo-externo.md`](docs/modelo-externo.md).
- Limite conhecido: nome próprio sem rótulo não é detectável por regras; a limpeza reduz risco, não garante anonimato.

## [0.5.2] - 21/12/2026

Correções e documentação. Ter a versão no código não quer dizer que ela esteja no ar.

- Quando a pergunta cita a lei pela sigla ou pelo nome junto com um tema ("demissão por justa causa CLT"), até 3 trechos dessa lei que combinam com o tema vêm antes dos demais. Medido nas perguntas do desenvolvedor: MRR@10 de 0,706 para 0,729 em dev (27) e de 0,703 para 0,693 em test (63), diferenças dentro da margem de erro; o trecho certo aparece entre os 4 mostrados em 24 de 27 (igual) e em 54 de 63 (antes 53). Perda conhecida: "No CDC o arrependimento em compra online é de trinta dias, correto?" mostra o art. 49 em 4º, e não mais em 1º.
- Cidade escrita depois do número da lei ("Lei 8.050/2026 de Cascavel") passa a ser reconhecida, e a lei de uma cidade não é mais entregue como se fosse de outra.
- Nome de lei ("Lei de Licitações nº 14.133") deixa de ser lido como se fosse município.
- Quando um dos artigos citados não existe na norma (ex.: "artigos 6 e 999 do CDC"), a resposta avisa.
- Depois de perguntar, a tela leva o foco e a rolagem até o resultado, sem animação para quem pede menos movimento.
- README e documentos: abertura com os limites, amostra ao lado dos números, OCR e abstenção com o que foi medido, publicação na Vercel.
- Uma conferência única antes de lançar (`scripts/pre_release.py`). A auditoria não aprova mais sem acervo para comparar.
- No modo Docker em produção, a API só sobe com o hash do banco (`JUSTINO_DB_SHA256`).

## [0.5.1] - 21/12/2026

Correções da versão com trechos. Ter a versão no código não quer dizer que ela esteja no ar.

Erros que vinham da 0.5.0:

- Perguntas como "art. 6º do CDC", "art. 7º da LGPD" e "art. 4º do ECA" ficavam sem resposta, mesmo com a norma no acervo: a sigla contava como termo não encontrado.
- "art. 5º da Constituição", sem a palavra "Federal", mostrava o art. 1099 do Código Civil.
- Um artigo que não existe na norma citada (ex.: "art. 999 do CDC") mostrava o artigo de mesmo número de outra lei. Agora o JUSTINO não responde e diz o motivo.
- A imagem publicada não levava os apelidos oficiais das leis (CDC, CLT e outros).

Avisos, telas e textos:

- Súmulas do STJ mostram a data do PDF no lugar de "Vigência conferida".
- Aparecem os avisos de trecho revogado ou vetado e de consolidação possivelmente desatualizada. O aviso de vigência não verificada aparece uma vez só.
- A versão publicada não oferece o formulário de comentário, que se perderia no reinício do servidor.
- A tela de espera não é mais anunciada a cada segundo pelo leitor de tela, e o modo inicial é sempre "só trechos".
- Textos de erro e de limite mais claros; a versão publicada não fala em "servidor local".

## [0.5.0] - 21/12/2026

Versão preparada para publicação restrita, **só com trechos**. Ter a versão no código não quer dizer que ela esteja no ar.

- Código de acesso exigido pela API (menos em `/health`) e tela de acesso na interface.
- Limite de pedidos por minuto, inclusive para tentativas com código errado.
- Modo produção: sem modelo de linguagem, sem depuração, só os endereços permitidos; `/diagnostico` fechado.
- Dockerfile, download verificado do banco ao ligar e [`docs/deploy-gratis.md`](docs/deploy-gratis.md).
- Número de versão único para pacote, API e interface, com teste que confere.
- Este histórico, a página de lançamento e o arquivo de testes automáticos (GitHub Actions).

## [0.4.0] - 21/12/2026

Interface web local ([relatório](docs/phase4-report.md)).

- API v1 local: perguntar, busca, unidade, norma e feedback.
- Interface em Next.js: conversa, pesquisa direta, fontes rastreáveis, avisos de vigência, histórico no navegador, feedback e diagnóstico.
- Validações novas no agente, que descartam respostas do modelo e mostram só os trechos.
- As métricas da 0.3.0 não foram refeitas depois dessas regras.
- Neste commit, `pyproject.toml` ainda dizia 0.3.0 e `web/package.json` 0.1.0; só a API dizia 0.4.0.

## [0.3.0] - 21/12/2026

Confiabilidade e avaliação ([relatório](docs/phase3-report.md), [integridade](docs/phase3-integrity-report.md)).

- OCR das páginas escaneadas, com confiança registrada e sem correção automática.
- Presença no acervo separada de vigência: 225 de 245 normas como "vigência não verificada".
- Busca por referência (lei, súmula, artigo) e abstenção antes de chamar o modelo.
- Agente com modelo local (`qwen2.5:1.5b`, provavelmente inadequado) e validador que falha fechado. Em 87 respostas geradas, 71% passaram no validador, o que **não** mede correção jurídica.
- Testes de segurança e licença Apache 2.0 apenas para o código original.

## [0.2.0] - 21/12/2026

Primeira versão no repositório ([relatório](docs/phase2-report.md)).

- Ingestão do acervo e respostas com trechos citados.
- Busca lexical (FTS5/BM25), semântica e híbrida, comparadas; a lexical ficou como padrão.
- Avaliação automática e documentação inicial.
