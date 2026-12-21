# Como lançar uma versão

O JUSTINO é **experimental e sem validação jurídica**. Lançar uma versão não muda isso.

## Qual número sobe (`MAIOR.MENOR.CORREÇÃO`)

| Sobe | Quando | Exemplo |
|---|---|---|
| CORREÇÃO (0.5.**1**) | conserto de erro ou de texto, sem função nova | aviso com erro de digitação |
| MENOR (0.**6**.0) | função nova, mudança de comportamento, da API ou das variáveis de ambiente | busca semântica ligada por padrão |
| MAIOR (**1**.0.0) | só com validação jurídica independente (etapa 3.3 concluída) e decisão do responsável | ainda não se aplica |

## Passo a passo

1. Mude o número em `src/justino/__init__.py`, `pyproject.toml`, `web/package.json` e `web/package-lock.json` (`cd web && npm version X.Y.Z --no-git-tag-version` cuida dos dois últimos).
2. Escreva a entrada no topo do [`CHANGELOG.md`](../CHANGELOG.md). Só o que o código, os testes ou os relatórios comprovam.
3. Rode as checagens abaixo. Falhou, não lança.
4. Faça o commit e a tag anotada no commit da versão: `git tag -a vX.Y.Z -m "JUSTINO X.Y.Z (experimental, sem validação jurídica)"`.
5. Peça a aprovação. Só depois: enviar a branch e a tag, juntar na `main`, criar release ou publicar.

## Checagens

Um comando só, na pasta que tem o acervo (`data/`) e depois de `cd web && npm ci`:

```bash
.venv/bin/python scripts/pre_release.py
```

Ele roda a auditoria de vazamento, os testes Python, a checagem de tipos, os testes e o `npm audit` da interface e, numa **cópia** do banco em `dist/` (fora do git), confere a integridade, imprime o SHA-256 e gera o relatório. Só termina com sucesso se tudo passar.

A auditoria procura trechos do acervo comparando com `data/raw`. Sem acervo (um worktree sem `data/` ou o GitHub Actions) ela responde "NÃO CONFERIDO" e falha: nada é dado como aprovado sem comparação.

O GitHub Actions ([`.github/workflows/testes.yml`](../.github/workflows/testes.yml)) roda os testes Python, os testes da interface e a checagem de tipos, sem acervo e sem segredo. Ele não substitui a auditoria.

## Quem aprova

O responsável pelo projeto (dono do repositório). Sem o "pode" dele não há envio ao GitHub, tag enviada, release, junção na `main` nem publicação.

## Cuidados

- Junte na `main` sem "squash": a tag aponta para um commit específico, e o squash cria outro.
- Tag já enviada não se move. Errou depois de enviar, lance a próxima CORREÇÃO.
- Nunca entram no git: acervo, bancos, vetores, conversas, personalidade, códigos de acesso e chaves.
