"""Interface de modelo de linguagem independente de provedor.

Qualquer provedor implementa `generate(system, user, ...) -> LLMResult`.
- `OllamaProvider` (local): recusa endereço que não seja loopback.
- `ExternoProvider` (API compatível com OpenAI, ex.: Free AI): só existe com
  configuração explícita, exige HTTPS e chave por variável de ambiente, e tem
  `externo=True` — é esse marcador que faz o agente limpar identificadores da
  pergunta, nunca enviar a persona privada e bloquear na incerteza
  (ver privacidade.py). O provedor pode usar o texto enviado para treinar
  modelos; quem pergunta precisa aceitar isso antes (ver api.py).
- `FakeProvider` serve a testes determinísticos.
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
    externo = False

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


class ExternoProvider:
    """API externa compatível com OpenAI (/chat/completions). Chave só em memória, nunca em log nem no nome."""

    externo = True

    def __init__(self, model: str, base_url: str, api_key: str, timeout: int = 120):
        u = urlparse(base_url or "")
        if u.scheme != "https" or not u.hostname:
            raise ValueError("Provedor externo exige endereço HTTPS válido (JUSTINO_LLM_BASE_URL).")
        if not api_key:
            raise ValueError("Provedor externo exige a chave em JUSTINO_LLM_API_KEY (variável de ambiente).")
        if not model:
            raise ValueError("Provedor externo exige o nome do modelo (JUSTINO_LLM=externo:<modelo>).")
        self.model, self.base, self.timeout = model, base_url.rstrip("/"), timeout
        self._key = api_key
        self.name = f"externo:{model}"

    def generate(self, system: str, user: str, *, temperature: float = 0.0, max_tokens: int = 600, seed: int = 0) -> LLMResult:
        body = {"model": self.model, "temperature": temperature, "max_tokens": max_tokens,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        req = urllib.request.Request(f"{self.base}/chat/completions", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", "Authorization": f"Bearer {self._key}"})
        t = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:  # noqa: S310 (HTTPS verificado no construtor)
                d = json.loads(r.read())
        except urllib.error.HTTPError as e:
            # Sem corpo do erro na exceção: ele pode ecoar o pedido.
            raise OSError(f"provedor externo respondeu HTTP {e.code}") from None
        uso = d.get("usage") or {}
        return LLMResult(d["choices"][0]["message"]["content"], self.model, time.perf_counter() - t,
                         uso.get("prompt_tokens"), uso.get("completion_tokens"), {"externo": True})


class FakeProvider:
    """Responde com uma função do prompt. Só para testes."""

    externo = False

    def __init__(self, fn: Callable[[str, str], str], name: str = "fake", externo: bool = False):
        self.fn, self.name, self.externo = fn, name, externo
        self.calls: list[tuple[str, str]] = []

    def generate(self, system: str, user: str, *, temperature: float = 0.0, max_tokens: int = 600, seed: int = 0) -> LLMResult:
        self.calls.append((system, user))
        return LLMResult(self.fn(system, user), self.name, 0.0)
