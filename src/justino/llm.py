"""Interface de modelo de linguagem independente de provedor.

Qualquer provedor implementa `generate(system, user, ...) -> LLMResult`. O acervo jurídico só pode ir a um modelo LOCAL:
`OllamaProvider` recusa endereço que não seja loopback (a autorização do projeto proíbe enviar o acervo a APIs externas).
`FakeProvider` serve a testes determinísticos.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Callable, Protocol
from urllib.parse import urlparse

LOOPBACK = {"localhost", "127.0.0.1", "::1"}


@dataclass
class LLMResult:
    text: str
    model: str
    latency_s: float
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    meta: dict = field(default_factory=dict)


class LLMProvider(Protocol):
    name: str

    def generate(self, system: str, user: str, *, temperature: float = 0.0, max_tokens: int = 600, seed: int = 0) -> LLMResult: ...


class OllamaProvider:
    def __init__(self, model: str, base_url: str = "http://localhost:11434", num_ctx: int = 4096, timeout: int = 600):
        host = urlparse(base_url).hostname
        if host not in LOOPBACK:
            raise ValueError("OllamaProvider só aceita endereço local (loopback): o acervo não pode sair desta máquina")
        self.model, self.base, self.num_ctx, self.timeout = model, base_url.rstrip("/"), num_ctx, timeout
        self.name = f"ollama:{model}"

    def disponivel(self, timeout: float = 2.0) -> bool:
        """O servidor local responde e o modelo está instalado? (consulta barata, sem gerar texto)"""
        try:
            with urllib.request.urlopen(f"{self.base}/api/tags", timeout=timeout) as r:  # noqa: S310 (loopback verificado no construtor)
                nomes = {m.get("name") for m in json.loads(r.read()).get("models", [])}
        except (OSError, ValueError):
            return False
        return self.model in nomes or f"{self.model}:latest" in nomes

    def generate(self, system: str, user: str, *, temperature: float = 0.0, max_tokens: int = 600, seed: int = 0) -> LLMResult:
        body = {"model": self.model, "stream": False,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "options": {"temperature": temperature, "seed": seed, "num_predict": max_tokens, "num_ctx": self.num_ctx}}
        req = urllib.request.Request(f"{self.base}/api/chat", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        t = time.perf_counter()
        for tentativa in range(4):   # o Ollama responde 503 por instantes ao trocar de modelo / sem memória livre
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:  # noqa: S310 (loopback verificado no construtor)
                    d = json.loads(r.read())
                break
            except urllib.error.HTTPError as e:
                if e.code not in (500, 503) or tentativa == 3:
                    raise
                time.sleep(10 * (tentativa + 1))
        return LLMResult(d["message"]["content"], self.model, time.perf_counter() - t, d.get("prompt_eval_count"), d.get("eval_count"),
                         {"load_s": (d.get("load_duration") or 0) / 1e9, "total_s": (d.get("total_duration") or 0) / 1e9})


class FakeProvider:
    """Responde com uma função do prompt. Só para testes."""

    def __init__(self, fn: Callable[[str, str], str], name: str = "fake"):
        self.fn, self.name = fn, name
        self.calls: list[tuple[str, str]] = []

    def generate(self, system: str, user: str, *, temperature: float = 0.0, max_tokens: int = 600, seed: int = 0) -> LLMResult:
        self.calls.append((system, user))
        return LLMResult(self.fn(system, user), self.name, 0.0)
