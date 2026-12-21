"""Código de acesso e limite por minuto da versão publicada (só trechos). Tudo em memória, sem banco, sem cadastro.

Os códigos vêm de JUSTINO_ACCESS_CODES (separados por vírgula) e nunca vão ao código nem ao git.
Sem JUSTINO_PRODUCAO=1 e sem códigos configurados, nada disso age: o uso local continua como era.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import threading
import time
from collections import deque

CABECALHO = "x-justino-codigo"
CODIGO_MAX = 128


def _int_env(nome: str, padrao: int) -> int:
    try:
        return max(0, int(os.environ.get(nome, padrao)))
    except ValueError:
        return padrao


class Janela:
    """Limite deslizante de 60 s por chave. `permitir` devolve (ok, segundos_ate_liberar)."""

    def __init__(self):
        self._h: dict[str, deque] = {}
        self._lock = threading.Lock()

    def permitir(self, chave: str, limite: int, agora: float | None = None) -> tuple[bool, int]:
        if limite <= 0:
            return True, 0
        t = time.monotonic() if agora is None else agora
        with self._lock:
            q = self._h.setdefault(chave, deque())
            while q and t - q[0] >= 60:
                q.popleft()
            if len(q) >= limite:
                return False, max(1, int(60 - (t - q[0])) + 1)
            q.append(t)
            if len(self._h) > 2000:   # chaves antigas não se acumulam
                for k in [k for k, v in self._h.items() if not v or t - v[-1] >= 60]:
                    self._h.pop(k, None)
            return True, 0


class Acesso:
    def __init__(self):
        self.janela = Janela()

    # configuração lida na hora (como o resto do Backend)
    @staticmethod
    def producao() -> bool:
        return os.environ.get("JUSTINO_PRODUCAO") == "1"

    @staticmethod
    def codigos() -> list[bytes]:
        bruto = os.environ.get("JUSTINO_ACCESS_CODES", "")
        return [c.strip().encode() for c in bruto.split(",") if c.strip()]

    def ativo(self) -> bool:
        return self.producao() or bool(self.codigos())

    @staticmethod
    def limite_caro() -> int:
        return _int_env("JUSTINO_LIMITE_CARO", 20 if Acesso.producao() else 0)

    @staticmethod
    def limite_geral() -> int:
        return _int_env("JUSTINO_LIMITE_GERAL", 120 if Acesso.producao() else 0)

    @staticmethod
    def limite_falhas() -> int:
        return _int_env("JUSTINO_LIMITE_FALHAS", 10 if Acesso.producao() else 0)

    def conferir(self, enviado: str | None) -> str | None:
        """Devolve uma identificação anônima do código (hash curto) se for válido; senão None. Compara em tempo constante."""
        if not enviado or len(enviado) > CODIGO_MAX:
            return None
        e = enviado.strip().encode()
        achou = None
        for c in self.codigos():
            if hmac.compare_digest(e, c):
                achou = c
        return None if achou is None else hashlib.sha256(achou).hexdigest()[:12]


def rota_cara(caminho: str) -> bool:
    """Rotas que gastam busca/CPU de verdade; as demais são só leitura de uma unidade."""
    return caminho in ("/api/perguntar", "/api/busca", "/search", "/answer")
