"""Dataset de treino da personalidade (SFT/LoRA): gerar, validar e barrar o que não pode entrar.

Princípio: o modelo NÃO decora leis nos pesos. Ele aprende o comportamento —
explicar simples, citar [E#], abster-se sem evidência — a partir de exemplos
revisados no mesmo formato da produção (pergunta + evidências -> resposta).
A lei continua vindo do acervo (RAG) em tempo de resposta.

Regras duras do dataset:
- cada exemplo declara `fonte` e `licenca`; sem licença que permita uso
  comercial pelo dono do produto, o exemplo é recusado;
- nada de dado pessoal ou processual de gente real: o validador roda a mesma
  limpeza de identificadores da produção e recusa exemplo com identificador
  ou número suspeito;
- resposta precisa citar [E#] existente nas evidências do próprio exemplo,
  ou ser a abstenção padrão;
- casos são sintéticos ou de fonte oficial pública; processo de terceiro,
  segredo de justiça e conversa de usuário nunca entram.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from .persona import PERSONA_PUBLICA
from .privacidade import limpar

# Licenças aceitas para modelo-base e para dados de treino. Qualquer outra
# (research, non-commercial, "só uso acadêmico", sem licença declarada) barra
# o treino: o JUSTINO é produto do dono e precisa poder ser vendido.
LICENCAS_COMERCIAIS = {"apache-2.0", "mit", "bsd-2-clause", "bsd-3-clause", "cc0-1.0",
                       "dominio-publico", "fonte-oficial-publica", "propria-sintetica"}
ABSTENCAO = "NÃO HÁ EVIDÊNCIA SUFICIENTE"


def licenca_ok(licenca: str | None) -> bool:
    return (licenca or "").strip().lower() in LICENCAS_COMERCIAIS


def validar_exemplo(ex: dict) -> list[str]:
    """Devolve a lista de problemas; vazia = exemplo pode entrar no treino."""
    problemas: list[str] = []
    for campo in ("pergunta", "resposta", "fonte", "licenca"):
        if not str(ex.get(campo) or "").strip():
            problemas.append(f"campo obrigatório vazio: {campo}")
    if problemas:
        return problemas
    if not licenca_ok(ex["licenca"]):
        problemas.append(f"licença não permite uso comercial ou não é reconhecida: {ex['licenca']}")
    evidencias = ex.get("evidencias") or []
    ids = {f"E{i}" for i in range(1, len(evidencias) + 1)}
    citados = set(re.findall(r"\[(E\d+)\]", ex["resposta"]))
    if ABSTENCAO in ex["resposta"].upper():
        if citados:
            problemas.append("abstenção não pode citar evidência")
    elif not citados:
        problemas.append("resposta sem citação [E#] e sem abstenção")
    elif not citados <= ids:
        problemas.append(f"citação fora das evidências do exemplo: {sorted(citados - ids)}")
    for rotulo, texto in (("pergunta", ex["pergunta"]), ("resposta", ex["resposta"]),
                          *[(f"evidencia {i}", e) for i, e in enumerate(evidencias, 1)]):
        limpeza = limpar(texto)
        if limpeza.bloqueado or limpeza.removidos:
            problemas.append(f"{rotulo} contém identificador ou número suspeito: {sorted(limpeza.removidos) or 'suspeito'}")
    return problemas


def para_chat(ex: dict) -> dict:
    """Formato de conversa (system/user/assistant) igual ao da produção."""
    blocos = "\n".join(f'<evidencia id="E{i}">\n{e}\n</evidencia>' for i, e in enumerate(ex.get("evidencias") or [], 1))
    usuario = (f"{blocos}\n\nPERGUNTA: {ex['pergunta']}" if blocos else f"PERGUNTA: {ex['pergunta']}")
    return {"messages": [{"role": "system", "content": PERSONA_PUBLICA},
                         {"role": "user", "content": usuario},
                         {"role": "assistant", "content": ex["resposta"]}],
            "fonte": ex["fonte"], "licenca": ex["licenca"]}


def gerar_dataset(entrada: Path, saida: Path) -> dict:
    """Lê exemplos revisados (.jsonl), valida todos e grava o dataset de treino.

    Um exemplo inválido reprova o lote inteiro: dataset de treino não entra
    'mais ou menos'. Devolve o manifesto com contagens e hash do arquivo.
    """
    exemplos = [json.loads(l) for l in entrada.read_text(encoding="utf8").splitlines() if l.strip()]
    erros = {i + 1: validar_exemplo(ex) for i, ex in enumerate(exemplos)}
    erros = {i: e for i, e in erros.items() if e}
    if erros:
        raise ValueError(f"dataset recusado: {len(erros)} exemplo(s) inválido(s): {erros}")
    linhas = [json.dumps(para_chat(ex), ensure_ascii=False) for ex in exemplos]
    saida.parent.mkdir(parents=True, exist_ok=True)
    conteudo = "\n".join(linhas) + "\n"
    saida.write_text(conteudo, encoding="utf8")
    return {"exemplos": len(exemplos),
            "abstencoes": sum(ABSTENCAO in ex["resposta"].upper() for ex in exemplos),
            "licencas": sorted({ex["licenca"] for ex in exemplos}),
            "sha256": hashlib.sha256(conteudo.encode()).hexdigest()}
