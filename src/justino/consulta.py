"""Tratamento de consulta/indexável para português (Fase 5, tarefa 5.2).

Só mexe na cópia indexável e nos tokens da consulta — o texto oficial
armazenado/exibido nunca passa por aqui.

- `fold`: minúsculas sem acento (a normalização de acentos do índice já é
  feita pelo tokenizer FTS5 `unicode61 remove_diacritics 2`; aqui é para
  comparar tokens fora do FTS).
- `radical`: radicalização leve por sufixos frequentes do português.
  Medida isolada no dev da Fase 5, ela PIOROU o ranking geral (ver
  docs/phase5-5.2-busca.md); fica disponível atrás de flag, desligada
  por padrão, e a cópia tratada é gravada no índice para a 5.3 poder
  reusar sem reingerir.
"""
from __future__ import annotations

import re
import unicodedata

_SUFIXOS = (
    "amentos", "amento", "idades", "idade", "acoes", "acao", "mente",
    "adores", "adora", "ador", "ados", "adas", "ado", "ada", "idos",
    "idas", "ido", "ida", "ando", "endo", "indo", "aram", "eram", "iram",
    "aria", "eria", "iria", "asse", "esse", "isse", "amos", "emos", "imos",
    "ais", "eis", "ois", "oes", "ao", "es", "s",
)


def fold(s: str) -> str:
    return unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()


def radical(token: str) -> str:
    t = fold(token)
    if len(t) <= 4 or t.isdigit():
        return t
    for suf in _SUFIXOS:
        if t.endswith(suf) and len(t) - len(suf) >= 3:
            return t[: -len(suf)]
    return t


def tratado(texto: str) -> str:
    """Cópia indexável tratada: tokens radicalizados, sem acento."""
    return " ".join(radical(t) for t in re.findall(r"[\wÀ-ÿ]+", texto.lower()))
