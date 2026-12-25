"""Limpeza de identificadores antes de qualquer texto sair para um modelo externo.

Decisão do projeto (21/12/2026): a busca roda no servidor do JUSTINO; só a
pergunta LIMPA pode sair para o provedor externo (que pode usar o texto para
treinar modelos). Identificador reconhecido vira marcador ([CPF], [EMAIL]...).
Se restar algo que PARECE identificador mas não foi reconhecido com certeza,
a limpeza bloqueia (fail-closed): quem chama deve cair para o modo só-trechos
e NÃO chamar o modelo externo.

Isto é redução de risco, não garantia: nome próprio sem contexto ("falei com
João Silva") não é detectável por regra. Por isso o modo externo também exige
código de acesso e aceite explícito de quem pergunta (ver api.py).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class Limpeza:
    texto: str
    removidos: dict[str, int] = field(default_factory=dict)   # tipo -> quantidade (nunca os valores)
    bloqueado: bool = False
    motivo: str | None = None


def _cpf_valido(digitos: str) -> bool:
    if len(digitos) != 11 or len(set(digitos)) == 1:
        return False
    for pos in (9, 10):
        soma = sum(int(digitos[i]) * (pos + 1 - i) for i in range(pos))
        if (soma * 10) % 11 % 10 != int(digitos[pos]):
            return False
    return True


def _cnpj_valido(digitos: str) -> bool:
    if len(digitos) != 14 or len(set(digitos)) == 1:
        return False
    for pos, pesos in ((12, [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]),
                       (13, [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])):
        resto = sum(int(digitos[i]) * pesos[i] for i in range(pos)) % 11
        if (0 if resto < 2 else 11 - resto) != int(digitos[pos]):
            return False
    return True


# Ordem importa: processo (CNJ) e documentos formatados antes dos números soltos.
_PADROES: list[tuple[str, re.Pattern, object]] = [
    ("processo", re.compile(r"\b\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4}\b"), None),
    ("email", re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b"), None),
    ("cpf", re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b"), lambda m: _cpf_valido(re.sub(r"\D", "", m))),
    ("cnpj", re.compile(r"\b\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}\b"), lambda m: _cnpj_valido(re.sub(r"\D", "", m))),
    ("telefone", re.compile(r"(?:\+55\s?)?(?:\(\d{2}\)\s?|\b\d{2}\s)9?\d{4}[- ]\d{4}\b"), None),
    ("telefone", re.compile(r"\b9\d{4}-\d{4}\b"), None),
    ("cep", re.compile(r"\b\d{5}-\d{3}\b"), None),
    ("rg", re.compile(r"\b\d{1,2}\.\d{3}\.\d{3}-[\dxX]\b"), None),
    ("cpf", re.compile(r"\b\d{11}\b"), lambda m: _cpf_valido(m)),
    ("cnpj", re.compile(r"\b\d{14}\b"), lambda m: _cnpj_valido(m)),
]

# Nome só sai quando vem rotulado ("meu nome é X", "cliente: X"): sem rótulo não
# dá para distinguir nome de pessoa de nome de lei/cidade, e apagar lei quebra a pergunta.
_RE_NOME_ROTULADO = re.compile(
    r"(?i)\b(meu nome [ée]|nome(?:\s+completo)?\s*[:=]|cliente\s*[:=]|autor\s*[:=]|r[ée]u\s*[:=]|"
    r"requerente\s*[:=]|advogad[oa]\s*[:=]|assinad[oa] por)\s+"
    r"([A-ZÀ-Ý][\wÀ-ÿ']+(?:\s+(?:d[aeo]s?\s+)?[A-ZÀ-Ý][\wÀ-ÿ']+){0,4})")

# O que sobra e parece identificador, mas não foi confirmado: bloqueia.
_SUSPEITOS: list[tuple[str, re.Pattern]] = [
    ("numero_longo", re.compile(r"\b\d{9,}\b")),                       # CPF/CNPJ/cartão sem formatação
    ("documento_formatado", re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b|\b\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}\b")),
    ("processo_parcial", re.compile(r"\b\d{7}-\d{2}\b")),
]


def limpar(texto: str) -> Limpeza:
    """Devolve o texto com marcadores no lugar dos identificadores.

    bloqueado=True quando sobra algo suspeito: nesse caso `texto` NÃO deve sair.
    """
    removidos: dict[str, int] = {}
    t = texto or ""

    def troca(tipo: str):
        def _f(m: re.Match) -> str:
            removidos[tipo] = removidos.get(tipo, 0) + 1
            return f"[{tipo.upper()}]"
        return _f

    t = _RE_NOME_ROTULADO.sub(lambda m: (removidos.__setitem__("nome", removidos.get("nome", 0) + 1),
                                        f"{m.group(1)} [NOME]")[1], t)
    for tipo, padrao, valida in _PADROES:
        if valida is None:
            t = padrao.sub(troca(tipo), t)
        else:
            # Formato certo mas dígito verificador errado: não apaga nem deixa
            # passar em silêncio — cai no bloqueio por suspeito abaixo.
            t = padrao.sub(lambda m, tipo=tipo, valida=valida: troca(tipo)(m) if valida(m.group(0)) else m.group(0), t)

    for nome, padrao in _SUSPEITOS:
        if padrao.search(t):
            return Limpeza(t, removidos, bloqueado=True,
                           motivo=(f"Restou um número que pode ser documento ou processo ({nome}) e a limpeza "
                                   "não tem certeza; por segurança a pergunta não sai para o modelo externo."))
    return Limpeza(t, removidos)
