"""API local do JUSTINO (somente leitura sobre o acervo; única escrita: o banco de feedback).

Execução local:  JUSTINO_DB=data/justino.db uvicorn justino.api:app --host 127.0.0.1 --port 8000 --no-access-log
Uso local: sem autenticação, NÃO expor na internet. Versão publicada (JUSTINO_PRODUCAO=1, ver docs/deploy-gratis.md): código de acesso em toda rota,
limite por minuto e só trechos, salvo se o modelo externo for ligado de propósito (JUSTINO_LLM=externo:<modelo> +
JUSTINO_LLM_BASE_URL + JUSTINO_LLM_API_KEY + JUSTINO_LLM_EXTERNO_ACEITE=1): aí a IA só responde com código de acesso,
aceite de quem pergunta e pergunta limpa de identificadores (ver privacidade.py). O acervo só é lido aqui; o navegador nunca fala com o banco.

Rotas v1 (usadas pela interface web): /api/status, /api/perguntar, /api/busca, /api/unidade/{id}, /api/norma/{id}, /api/feedback.
Rotas legadas (protótipo da Fase 2, mantidas): /health, /search, /answer.

Segurança: aceita só Host local, recusa POST com Origin estranho, não registra o texto das consultas, devolve erros sem
detalhes internos, e NUNCA devolve a personalidade privada nem a resposta bruta do modelo (exceto JUSTINO_DEBUG=1, só para desenvolvimento).
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import __version__
from .acesso import CABECALHO, Acesso, rota_cara
from .advanced import ESFERAS, Directed
from .agent import Agent
from .answer import Gate, answer, unit_warnings
from .integrity import STJ_SEM_CANCELAMENTO, unit_legal_status
from .vigencia import estado_dispositivo
from .llm import ExternoProvider, OllamaProvider
from .retrieval import Corpus, Lexical, rrf
from .refs import parse
from .semantica import carregar
from .temas import tema

VERSION = __version__
MIN_COV = float(os.environ.get("JUSTINO_MIN_COVERAGE", "0.35"))  # limiar escolhido no conjunto dev (ver docs/phase2-report.md)
AVISO_EXPERIMENTAL = ("JUSTINO é um projeto experimental. Não foi validado juridicamente e não substitui um advogado habilitado. "
                      "Confira sempre a fonte oficial.")
TRECHO_MAX = 1200
HOSTS_PADRAO = {"127.0.0.1", "localhost", "::1", "testserver"}
ROTULO_STATUS = {
    "vigente_confirmada": ("Vigência conferida", "info"), "revogada": ("Revogada", "critico"), "sumula_cancelada": ("Súmula cancelada", "critico"),
    "parcialmente_revogada": ("Parcialmente revogada", "atencao"), "alterada": ("Alterada", "atencao"),
    "vigencia_nao_verificada": ("Vigência não verificada", "neutro"), "documento_incompleto": ("Documento incompleto", "atencao"),
}


class ErroApi(Exception):
    def __init__(self, status: int, codigo: str, mensagem: str):
        self.status, self.codigo, self.mensagem = status, codigo, mensagem


def _erro(status: int, codigo: str, mensagem: str) -> JSONResponse:
    return JSONResponse({"erro": {"codigo": codigo, "mensagem": mensagem}}, status_code=status)


def _host(h: str | None) -> str:
    h = h or ""
    if h.startswith("["):
        return h[1:].split("]")[0]
    return h.rsplit(":", 1)[0] if h.count(":") == 1 else h


def _fonte_http(valor: str | None) -> str | None:
    """Só expõe link oficial (http/https). Nome de fonte ou caminho local nunca vira link."""
    return valor if valor and re.match(r"https?://[^\s]+$", valor) else None


def _fonte_segura(valor: str | None) -> str | None:
    if not valor or valor.startswith("/") or re.search(r"[A-Za-z]:\\|/home/|/Users/", valor):
        return None
    return valor


def status_publico(st: dict | None) -> dict | None:
    if not st:
        return None
    rot, grav = ROTULO_STATUS.get(st["classe"], (st["classe"], "neutro"))
    if st["classe"] == "vigente_confirmada" and st.get("nivel") == "unidade":   # súmula do STJ: sem selo de aprovação
        rot, grav = STJ_SEM_CANCELAMENTO, "neutro"
    return {"classe": st["classe"], "rotulo": rot, "gravidade": grav, "vigencia": st.get("vigencia"), "nivel": st.get("nivel"),
            "fonte": _fonte_segura(st.get("fonte")), "verificado_em": st.get("verificado_em"), "observacao": st.get("observacao") or None}


class _Estado:
    """Recursos de UMA thread: o SQLite não pode trocar de thread e o Directed guarda `.last` por consulta."""

    def __init__(self, backend: "Backend"):
        db = backend.db()
        if not os.path.exists(db):
            raise ErroApi(503, "banco_ausente", "Banco do acervo não encontrado. Rode a ingestão (python -m justino.ingest).")
        self.corpus = Corpus(db)
        # modos 5.2/5.3: Gate conta frase leiga como coberta via léxico de sinônimos
        if backend.modo_recuperacao() in ("A52", "C52_minilm"):
            from .advanced import Lexicon

            self.gate = Gate(self.corpus, lexicon=Lexicon.load())
        else:
            self.gate = Gate(self.corpus)
        base = backend.base_retriever(self.corpus)
        self.base = base
        self.directed = Directed(base, self.corpus)
        self._agent: Agent | None = None
        self.backend = backend

    def buscar(self, q: str, k: int, esferas: list[str] | None):
        if self.backend.modo_recuperacao() != "A" or not parse(q, self.gate.aliases).vazio():
            return self.directed.search(q, k=k, esferas=esferas), "", None

        indice = self.backend.indice(self.corpus)
        if indice is not None:
            lexicais = self.directed.search(q, k=50, esferas=esferas)
            densos = indice.buscar(q, esferas, 50)
            if densos:
                hits = rrf([densos, lexicais], k=k, c=1, weights=[2.5, 1])
                return hits, "", densos[0].score
            return lexicais[:k], "", None

        # Compatibilidade com instalações sem o índice local.
        original = self.directed.search(q, k=k, esferas=esferas)
        foco = tema(q)
        if not foco:
            return original, "", None
        relacionados = self.directed.search(foco, k=k, esferas=esferas)
        return rrf([relacionados, original], k=k, c=3, weights=[2, 1]), foco, None

    def agent(self) -> Agent:
        prov = self.backend.provider()
        if prov is None:
            raise ErroApi(409, "modelo_indisponivel", "Nenhum modelo configurado. Use o modo de trechos (sem geração de texto).")
        if self._agent is None or self._agent.provider is not prov:
            self._agent = Agent(self.corpus, self.directed, prov)
        return self._agent


class Backend:
    def __init__(self, db: str | None = None, provider="env", feedback_db: str | None = None, workers: int | None = None, debug: bool | None = None):
        self._db, self._provider_arg, self._feedback = db, provider, feedback_db
        self.debug = (os.environ.get("JUSTINO_DEBUG") == "1") if debug is None else debug
        if Acesso.producao():
            self.debug = False   # depuração nunca na versão publicada
        self.acesso = Acesso()
        self.local = threading.local()
        self.gen = 0
        self.pool = ThreadPoolExecutor(max_workers=workers or int(os.environ.get("JUSTINO_WORKERS", "4")), thread_name_prefix="justino")
        self.gerando = threading.BoundedSemaphore(1)   # o PC tem pouca memória: uma geração de texto por vez
        self._prov = None
        self._prov_gen = -1
        self._fb_lock = threading.Lock()
        self._indice_lock = threading.Lock()
        self._indice_gen = -1
        self._indice = None
        self.iniciado = time.time()

    # -- configuração lida na hora (permite testes e troca de ambiente) -----------------------
    def db(self) -> str:
        return self._db or os.environ.get("JUSTINO_DB", "data/justino.db")

    def feedback_path(self) -> str:
        return self._feedback or os.environ.get("JUSTINO_FEEDBACK_DB", "data/feedback.db")

    def hosts(self) -> set[str]:
        extra = {h.strip() for h in os.environ.get("JUSTINO_ALLOWED_HOSTS", "").split(",") if h.strip()}
        if Acesso.producao():   # versão publicada: só o endereço do próprio servidor (sem localhost)
            return extra
        return HOSTS_PADRAO | extra

    def modo_recuperacao(self) -> str:
        return os.environ.get("JUSTINO_RETRIEVAL", "A")

    def base_retriever(self, corpus: Corpus):
        mode = self.modo_recuperacao()
        if mode == "A":
            return Lexical(corpus)
        if mode in ("A52", "C52_minilm"):
            # Fase 5.2/5.3: combinado pesos+sinônimos (Directed envolve por fora);
            # C52 = RRF lexical×denso 3:1, padrão recomendado na 5.3. Sem matriz/
            # modelo, cai para só palavras — caminho de volta, nunca quebra.
            from .advanced import Lexicon

            lex = Lexical(corpus, pesos=(3, 3, 2, 2, 1), lexicon=Lexicon.load())
            if mode == "A52":
                return lex
            try:
                from .embed import MODELS
                from .retrieval import Dense, Hybrid

                den = Dense(corpus, os.path.join(os.environ.get("JUSTINO_INDEX", "data/index"),
                                                 "emb_minilm.npy"), MODELS["minilm"], "minilm")
                return Hybrid(lex, den, weights=[3, 1])
            except Exception:
                return lex
        from .embed import MODELS   # ex.: C_minilm, B_minilm; exige data/index/emb_*.npy
        from .retrieval import Dense, Hybrid
        kind, tag = mode.split("_")
        den = Dense(corpus, os.path.join(os.environ.get("JUSTINO_INDEX", "data/index"), f"emb_{tag}.npy"), MODELS[tag], tag)
        return den if kind == "B" else Hybrid(Lexical(corpus), den)

    def provider(self):
        if self._prov_gen != self.gen:
            arg = self._provider_arg
            if arg == "env":
                nome = os.environ.get("JUSTINO_LLM", "ollama:qwen2.5:1.5b")
                if Acesso.producao() and not nome.startswith("externo:"):
                    nome = "none"   # publicada: trechos, salvo modelo externo ligado de propósito (abaixo)
                if nome in ("", "none"):
                    arg = None
                elif nome.startswith("ollama:"):
                    arg = OllamaProvider(nome.split(":", 1)[1], os.environ.get("JUSTINO_OLLAMA_URL", "http://localhost:11434"),
                                         timeout=int(os.environ.get("JUSTINO_LLM_TIMEOUT", "180")))
                elif nome.startswith("externo:"):
                    if os.environ.get("JUSTINO_LLM_EXTERNO_ACEITE") != "1":
                        raise ErroApi(500, "configuracao",
                                      "Modelo externo desligado: defina JUSTINO_LLM_EXTERNO_ACEITE=1 só se aceita que a pergunta limpa e os trechos citados saiam para o provedor, que pode usá-los para treinar modelos.")
                    try:
                        arg = ExternoProvider(nome.split(":", 1)[1], os.environ.get("JUSTINO_LLM_BASE_URL", ""),
                                              os.environ.get("JUSTINO_LLM_API_KEY", ""),
                                              timeout=int(os.environ.get("JUSTINO_LLM_TIMEOUT", "120")))
                    except ValueError as e:
                        raise ErroApi(500, "configuracao", str(e)) from None
                else:
                    raise ErroApi(500, "configuracao", "JUSTINO_LLM deve ser 'none', 'ollama:<modelo>' ou 'externo:<modelo>'.")
            self._prov, self._prov_gen = arg, self.gen
        return self._prov

    def indice(self, corpus):
        # Uma sessão ONNX compartilhada, sem compartilhar conexões SQLite.
        with self._indice_lock:
            if self._indice_gen != self.gen:
                self._indice = carregar(self.db(), corpus)
                self._indice_gen = self.gen
            return self._indice

    def estado(self) -> _Estado:
        e = getattr(self.local, "e", None)
        if e is None or getattr(self.local, "gen", -1) != self.gen:
            e = self.local.e = _Estado(self)
            self.local.gen = self.gen
        return e

    def reset(self):
        self.gen += 1

    cache_clear = reset   # compatível com o `_state.cache_clear()` do protótipo

    async def run(self, fn, *a):
        return await asyncio.get_running_loop().run_in_executor(self.pool, fn, *a)


# -- modelos de entrada -----------------------------------------------------------------------------------------
class PerguntaIn(BaseModel):
    pergunta: str = Field(min_length=2, max_length=500)
    esferas: list[str] | None = Field(default=None, max_length=4)
    modo: str = Field(default="agente", pattern="^(agente|trechos)$")
    aceite_externo: bool = False   # obrigatório quando o modelo é externo: a pergunta limpa pode treinar o modelo do provedor


class BuscaIn(BaseModel):
    q: str = Field(min_length=2, max_length=500)
    esferas: list[str] | None = Field(default=None, max_length=4)
    k: int = Field(default=10, ge=1, le=20)


class FeedbackIn(BaseModel):
    avaliacao: str = Field(pattern="^(util|inutil|erro)$")
    comentario: str | None = Field(default=None, max_length=1000)
    unit_ids: list[str] = Field(default_factory=list, max_length=12)
    abstencao: bool | None = None
    modo: str | None = Field(default=None, max_length=20)
    consulta: str | None = Field(default=None, max_length=500)   # só é gravada se o usuário marcar a opção no formulário
    resposta_id: str | None = Field(default=None, max_length=64)


def _esferas(v: list[str] | None) -> list[str] | None:
    if not v:
        return None
    ruins = set(v) - ESFERAS
    if ruins:
        raise ErroApi(422, "esfera_invalida", "Esfera inválida: " + ", ".join(sorted(ruins)) + ". Use federal, estadual, municipal ou tribunal.")
    return sorted(set(v))


def _fonte_unidade(c: Corpus, unit_id: str, eid: str | None = None, avisos: list[str] | None = None) -> dict | None:
    u = c.unit(unit_id)
    if not u:
        return None
    st = unit_legal_status(c.con, unit_id)
    texto = u["text"]
    return {"id": eid, "unit_id": u["unit_id"], "norm_id": u["norm_id"], "norma": u["norma"], "rotulo": u["label"], "tipo": u["kind"],
            "esfera": u["esfera"], "trecho": texto[:TRECHO_MAX], "trecho_truncado": len(texto) > TRECHO_MAX,
            "status": status_publico(st), "avisos": avisos if avisos is not None else unit_warnings(u, st), "link_oficial": _fonte_http(u["fonte"])}


def _referencias(refs: list[dict]) -> list[dict]:
    out = []
    for r in refs or []:
        out.append({"referencia": r.get("referencia"), "presenca": r.get("presenca"), "norm_ids": r.get("norm_ids", []),
                    "classe_juridica": r.get("classe_juridica"), "observacao": r.get("observacao") or None, "n_mencoes": r.get("n_mencoes", 0),
                    "mencoes": [{"unit_id": m.get("unit_id"), "norma_que_cita": m.get("norma_que_cita")} for m in (r.get("mencoes") or [])[:5]]})
    return out


def _categoria(refs: list[dict], motivo: str | None, tem_validacao_falha: bool) -> str:
    pres = {r.get("presenca") for r in refs or []}
    if "apenas_mencionada" in pres:
        return "apenas_mencionada"
    if "ausente" in pres:
        return "ausente"
    if tem_validacao_falha:
        return "validacao"
    m = (motivo or "").lower()
    if "instru" in m or "dados sensíveis" in m or "altera" in m:
        return "pedido_recusado"
    if "vazia" in m or "nada recuperado" in m:
        return "vazia"
    return "evidencia_insuficiente"


# -- criação do app ----------------------------------------------------------------------------------------------
def create_app(db: str | None = None, provider="env", feedback_db: str | None = None, debug: bool | None = None, workers: int | None = None) -> FastAPI:
    be = Backend(db, provider, feedback_db, workers, debug)
    app = FastAPI(title="JUSTINO (local)", version=VERSION, docs_url="/docs" if be.debug else None, redoc_url=None, openapi_url="/openapi.json" if be.debug else None)
    app.state.backend = be

    @app.middleware("http")
    async def seguranca(request: Request, call_next):
        caminho = request.url.path
        if caminho != "/health":   # /health só diz "ok" (verificação da plataforma); o resto passa pelas defesas abaixo
            host = _host(request.headers.get("host"))
            if host not in be.hosts():
                return _erro(400, "host_invalido", "Endereço não permitido.")
            origem = request.headers.get("origin")
            if request.method not in ("GET", "HEAD", "OPTIONS") and origem and (urlparse(origem).hostname or "") not in be.hosts():
                return _erro(403, "origem_invalida", "Origem não permitida.")
            bloqueio = _porteiro(be.acesso, request, caminho)
            if bloqueio is not None:
                return bloqueio
        try:
            resp = await call_next(request)
        except ErroApi as e:
            resp = _erro(e.status, e.codigo, e.mensagem)
        except Exception:   # noqa: BLE001  nunca devolver pilha nem texto da consulta
            resp = _erro(500, "erro_interno", "Erro interno ao processar o pedido.")
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Cache-Control"] = "no-store"
        resp.headers["Referrer-Policy"] = "no-referrer"
        return resp

    @app.exception_handler(ErroApi)
    async def _h_erro(_, e: ErroApi):
        return _erro(e.status, e.codigo, e.mensagem)

    @app.exception_handler(StarletteHTTPException)
    async def _h_http(_, e: StarletteHTTPException):
        return _erro(e.status_code, "nao_encontrado" if e.status_code == 404 else "erro_http", str(e.detail) if e.status_code != 404 else "Recurso não encontrado.")

    @app.exception_handler(RequestValidationError)
    async def _h_val(_, e: RequestValidationError):
        campos = sorted({str(x["loc"][-1]) for x in e.errors() if x.get("loc")})
        return _erro(422, "pedido_invalido", "Pedido inválido (" + ", ".join(campos) + "). Confira o tamanho e o formato dos campos.")

    # -- v1 --------------------------------------------------------------------------------------------------
    @app.get("/api/status")
    async def api_status():
        def f():
            e = be.estado()
            con = e.corpus.con
            q = lambda s: con.execute(s).fetchall()   # noqa: E731
            por_esfera = dict(q("SELECT esfera,COUNT(*) FROM norms GROUP BY esfera"))
            try:
                por_classe = dict(q("SELECT classe,COUNT(*) FROM norm_status GROUP BY classe"))
                presenca = dict(q("SELECT presenca,COUNT(*) FROM norm_status GROUP BY presenca"))
            except sqlite3.OperationalError:
                por_classe, presenca = None, None
            return {"normas": sum(por_esfera.values()), "unidades": q("SELECT COUNT(*) FROM units")[0][0], "por_esfera": por_esfera,
                    "por_classe": por_classe, "por_presenca": presenca, "baixado_ate": (q("SELECT MAX(baixado_em) FROM norms")[0][0] or None)}
        acervo = await be.run(f)
        prov = be.provider()
        disp = None
        if prov is not None and hasattr(prov, "disponivel"):
            disp = await be.run(prov.disponivel)
        elif prov is not None and not getattr(prov, "externo", False):
            disp = True   # externo: não testamos o provedor a cada status; disponivel fica None (não verificado)
        return {"versao": VERSION, "aviso": AVISO_EXPERIMENTAL, "acervo": acervo, "recuperacao": be.modo_recuperacao(), "esferas": sorted(ESFERAS),
                "modelo": {"nome": getattr(prov, "name", None), "disponivel": disp, "configurado": prov is not None,
                           "externo": bool(getattr(prov, "externo", False))},
                "feedback": {"gravavel": _feedback_gravavel(be)}, "depuracao": be.debug, "sem_validacao_juridica": True,
                "acervo_atual_ate": None, "nota_atualidade": "O acervo não é declarado atualizado; confira a fonte oficial."}

    @app.post("/api/perguntar")
    async def api_perguntar(body: PerguntaIn):
        esf = _esferas(body.esferas)
        t0 = time.perf_counter()
        prov_externo = bool(getattr(be.provider(), "externo", False)) if body.modo == "agente" else False
        if body.modo == "agente" and prov_externo and not body.aceite_externo:
            raise ErroApi(422, "aceite_externo_necessario",
                          "Para a resposta escrita pela IA externa, confirme o aceite: a pergunta, limpa de identificadores, e os trechos citados saem para o provedor, que pode usá-los para treinar modelos. Sem aceite, use o modo só-trechos.")
        if body.modo == "trechos" or (be.acesso.producao() and not prov_externo):   # publicada sem modelo externo: só trechos
            def f():
                e = be.estado()
                hits, foco, similaridade = e.buscar(body.pergunta, k=10, esferas=esf)
                r = answer(e.corpus, body.pergunta, hits, gate=e.gate, min_cov=MIN_COV, top_n=4,
                           foco=foco, similaridade=similaridade)
                fontes = [_fonte_unidade(e.corpus, c["unit_id"], f"E{i}", c["avisos"]) for i, c in enumerate(r["citacoes"], 1)]
                for x in fontes:
                    if x:
                        x["direto"] = x["unit_id"] in e.directed.last.diretos
                return {"modo": "trechos", "abstem": r["abstem"], "motivo_abstencao": r["motivo_abstencao"], "resposta": None, "fontes": [x for x in fontes if x],
                        "referencias_consultadas": _referencias(r["status_referencias"]), "validacao": None, "avisos": r["avisos"], "limitacoes": [r["aviso"]],
                        "categoria_abstencao": _categoria(r["status_referencias"], r["motivo_abstencao"], False) if r["abstem"] else None,
                        "modelo": None, "latencia_llm_s": None, "intencao": None, "filtros": {"esferas": esf}}
            out = await be.run(f)
        else:
            prov = be.provider()
            if prov is None:
                raise ErroApi(409, "modelo_indisponivel", "Nenhum modelo configurado. Use o modo de trechos (sem geração de texto).")
            if hasattr(prov, "disponivel") and not await be.run(prov.disponivel):
                raise ErroApi(503, "modelo_indisponivel", "O modelo local não está respondendo (o Ollama está ligado e o modelo instalado?). Use o modo de trechos.")
            if not be.gerando.acquire(blocking=False):
                raise ErroApi(429, "ocupado", "Já existe uma resposta sendo gerada. Aguarde terminar e tente de novo.")

            def g():
                try:
                    e = be.estado()
                    r = e.agent().ask(body.pergunta, esferas=esf, debug=be.debug)
                    fontes = [x for x in (_fonte_unidade(e.corpus, ev["unit_id"], ev["id"], ev["avisos"]) for ev in r["evidencias"]) if x]
                    v = r.get("validacao")
                    falha = bool(v and not v.get("aprovada"))
                    o = {"modo": "agente", "abstem": r["abstem"], "motivo_abstencao": r["motivo_abstencao"], "resposta": r["resposta"], "fontes": fontes,
                         "privacidade": r.get("privacidade"),
                         "referencias_consultadas": _referencias(e.gate.check(body.pergunta)["referencias"]), "avisos": r.get("avisos_estruturados", []),
                         "limitacoes": r["limitacoes"], "validacao": _validacao_publica(v), "categoria_abstencao": _categoria(r.get("status_referencias", []), r["motivo_abstencao"], falha) if r["abstem"] else None,
                         "modelo": r["modelo"], "latencia_llm_s": r["latencia_llm_s"], "intencao": r.get("intencao"), "filtros": {"esferas": esf},
                         "em_quarentena": r.get("evidencias_em_quarentena", [])}
                    if be.debug:
                        o["debug"] = {"resposta_bruta": r.get("resposta_bruta"), "tokens": r.get("tokens"), "prompt_version": r.get("prompt_version")}
                    return o
                finally:
                    be.gerando.release()
            try:
                out = await be.run(g)
            except OSError as ex:   # modelo caiu ou estourou o tempo no meio da geração
                raise ErroApi(504 if isinstance(ex, TimeoutError) else 503, "modelo_falhou", "O modelo não terminou a resposta. Tente o modo de trechos.") from None
        out["tempo_s"] = round(time.perf_counter() - t0, 2)
        out["aviso"] = AVISO_EXPERIMENTAL
        out["resposta_id"] = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
        return out

    @app.post("/api/busca")
    async def api_busca(body: BuscaIn):
        esf = _esferas(body.esferas)

        def f():
            e = be.estado()
            hits, _, _ = e.buscar(body.q, k=body.k, esferas=esf)
            ex = e.directed.last
            chk = e.gate.check(body.q)
            res = []
            for h in hits:
                x = _fonte_unidade(e.corpus, h.unit_id)
                if x:
                    x["direto"] = h.unit_id in ex.diretos
                    res.append(x)
            return {"consulta": body.q, "resultados": res, "referencias": _referencias(chk["referencias"]), "motivo_abstencao": chk["motivo"],
                    "aproximados": bool(chk["motivo"]), "filtros": {"esferas": esf}, "removidos_por_filtro": ex.removidos_por_filtro, "normas_alvo": ex.normas_alvo,
                    "aviso": AVISO_EXPERIMENTAL}
        return await be.run(f)

    @app.get("/api/unidade/{unit_id:path}")
    async def api_unidade(unit_id: str):
        def f():
            e = be.estado()
            u = e.corpus.unit(unit_id)
            if not u:
                raise ErroApi(404, "nao_encontrado", "Unidade não encontrada no acervo.")
            st = unit_legal_status(e.corpus.con, unit_id)
            ordem = [r[0] for r in e.corpus.con.execute("SELECT unit_id FROM units WHERE norm_id=? ORDER BY rowid", (u["norm_id"],))]
            i = ordem.index(unit_id)
            # Fase 5.4: trilha hierárquica, remissões e artigo pai (a unidade
            # citável já é o artigo inteiro; expandir = texto completo dele,
            # sem misturar com trilha/remissão, que vão em campos próprios)
            trilha = [p.strip() for p in (u["heading"] or "").split(">") if p.strip()]
            pai = ({"unit_id": u["unit_id"], "rotulo": u["label"], "texto": u["text"]}
                   if u["kind"] == "artigo" else None)
            return {"unit_id": u["unit_id"], "norm_id": u["norm_id"], "norma": u["norma"], "rotulo": u["label"], "titulo": u["heading"] or None, "tipo": u["kind"],
                    "trilha": trilha, "artigo_pai": pai, "remissoes": e.corpus.remissoes(unit_id),
                    # Fase 5.5: vigência versionada do dispositivo (selo só com prova registrada)
                    "vigencia": (lambda v: {**v, "fonte": _fonte_segura(v.get("fonte"))} if v else None)(
                        estado_dispositivo(e.corpus.con, unit_id)),
                    "esfera": u["esfera"], "texto": u["text"], "status": status_publico(st), "avisos": unit_warnings(u, st), "link_oficial": _fonte_http(u["fonte"]),
                    "baixado_em": u["baixado_em"] or None, "anterior": ordem[i - 1] if i else None, "proxima": ordem[i + 1] if i + 1 < len(ordem) else None,
                    "aviso": AVISO_EXPERIMENTAL}
        return await be.run(f)

    @app.get("/api/norma/{norm_id}")
    async def api_norma(norm_id: str):
        def f():
            e = be.estado()
            con = e.corpus.con
            n = con.execute("SELECT norm_id,titulo,tipo,esfera,nivel,numero,data,ementa,fonte,baixado_em FROM norms WHERE norm_id=?", (norm_id,)).fetchone()
            if not n:
                raise ErroApi(404, "nao_encontrado", "Norma não encontrada no acervo.")
            st = _status_norma(con, norm_id)
            unidades = [{"unit_id": r[0], "rotulo": r[1], "tipo": r[2]} for r in con.execute(
                "SELECT unit_id,label,kind FROM units WHERE norm_id=? ORDER BY rowid LIMIT 3000", (norm_id,))]
            total = con.execute("SELECT COUNT(*) FROM units WHERE norm_id=?", (norm_id,)).fetchone()[0]
            return {"norm_id": n[0], "titulo": n[1], "tipo": n[2], "esfera": n[3], "numero": n[5] or None, "data": n[6] or None, "ementa": n[7] or None,
                    "link_oficial": _fonte_http(n[8]), "baixado_em": n[9] or None, "status": status_publico(st), "avisos": unit_warnings(
                        {"situacao": "", "flags": ""}, st), "unidades": unidades, "total_unidades": total, "aviso": AVISO_EXPERIMENTAL}
        return await be.run(f)

    @app.post("/api/feedback")
    async def api_feedback(body: FeedbackIn):
        if not _feedback_gravavel(be):
            raise ErroApi(503, "feedback_indisponivel", "O envio de comentários está desligado nesta versão.")

        def f():
            path = Path(be.feedback_path())
            with be._fb_lock:
                path.parent.mkdir(parents=True, exist_ok=True)
                con = sqlite3.connect(path)
                try:
                    con.execute("CREATE TABLE IF NOT EXISTS feedback(id INTEGER PRIMARY KEY, criado_em TEXT, avaliacao TEXT, comentario TEXT, unit_ids TEXT, "
                                "abstencao INTEGER, modo TEXT, consulta TEXT, resposta_id TEXT)")
                    con.execute("INSERT INTO feedback(criado_em,avaliacao,comentario,unit_ids,abstencao,modo,consulta,resposta_id) VALUES (?,?,?,?,?,?,?,?)",
                                (datetime.now(timezone.utc).isoformat(timespec="seconds"), body.avaliacao, body.comentario, json.dumps(body.unit_ids),
                                 None if body.abstencao is None else int(body.abstencao), body.modo, body.consulta, body.resposta_id))
                    con.commit()
                finally:
                    con.close()
            return {"ok": True}
        try:
            return await be.run(f)
        except OSError:
            raise ErroApi(500, "feedback_indisponivel", "Não foi possível gravar o feedback neste computador.") from None

    # -- legadas (protótipo; mantidas) --------------------------------------------------------------------------
    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/search")
    async def search(q: str = Query(min_length=2, max_length=500), k: int = Query(5, ge=1, le=20)):
        def f():
            e = be.estado()
            out = []
            for h in e.base.search(q, k=k):
                u = e.corpus.unit(h.unit_id)
                if u:
                    out.append({"unit_id": u["unit_id"], "norma": u["norma"], "rotulo": u["label"], "score": h.score, "situacao": u["situacao"], "trecho": u["text"][:500]})
            return {"consulta": q, "resultados": out}
        return await be.run(f)

    @app.get("/answer")
    async def get_answer(q: str = Query(min_length=2, max_length=500)):
        def f():
            e = be.estado()
            return answer(e.corpus, q, e.base.search(q, k=10), e.gate, min_cov=MIN_COV)
        return await be.run(f)

    return app


def _porteiro(ac: Acesso, request: Request, caminho: str) -> JSONResponse | None:
    """Código de acesso e limites por minuto. Sem código válido nada do acervo sai; a resposta é a mesma para 'sem código' e 'código errado'."""
    if not ac.ativo():
        return None
    if not ac.codigos():
        return _erro(503, "acesso_nao_configurado", "Serviço indisponível.")
    quem = ac.conferir(request.headers.get(CABECALHO))
    if quem is None:
        ok, espera = ac.janela.permitir("falhas", ac.limite_falhas())
        if not ok:
            r = _erro(429, "muitas_tentativas", "Muitas tentativas. Aguarde um minuto.")
            r.headers["Retry-After"] = str(espera)
            return r
        return _erro(401, "acesso_negado", "Código de acesso ausente ou incorreto.")
    caro = rota_cara(caminho)
    ok, espera = ac.janela.permitir(f"{quem}:{'caro' if caro else 'geral'}", ac.limite_caro() if caro else ac.limite_geral())
    if not ok:
        r = _erro(429, "limite_por_minuto", "Muitos pedidos em pouco tempo. Aguarde um instante e tente de novo.")
        r.headers["Retry-After"] = str(espera)
        return r
    return None


def _status_norma(con, norm_id: str) -> dict | None:
    try:
        r = con.execute("SELECT classe,vigencia,fonte_verificacao,verificado_em,descricao,marcadores,presenca FROM norm_status WHERE norm_id=?", (norm_id,)).fetchone()
    except sqlite3.OperationalError:
        return None
    return None if not r else {"nivel": "norma", "classe": r[0], "vigencia": r[1], "fonte": r[2], "verificado_em": r[3], "observacao": r[4],
                               "marcadores": json.loads(r[5] or "{}"), "presenca": r[6]}


def _validacao_publica(v: dict | None) -> dict | None:
    """Resumo técnico da validação automática. NÃO é indicador de confiança nem de correção jurídica."""
    if not v:
        return None
    return {"aprovada": v["aprovada"], "citacoes_validas": v["citacoes_validas"], "citacoes_invalidas": v["citacoes_invalidas"],
            "referencias_sem_suporte": v["referencias_sem_suporte"], "referencias_so_mencionadas": v["referencias_so_mencionadas"],
            "sem_citacao": v["sem_citacao"], "nao_cita_unidade_pedida": v.get("nao_cita_unidade_pedida", False),
            "citacao_sem_apoio_na_evidencia": v.get("citacao_sem_apoio_na_evidencia", []), "copia_do_exemplo": v.get("copia_do_exemplo", False)}


def _feedback_gravavel(be: Backend) -> bool:
    if be.acesso.producao():   # no plano gratuito o disco some no reinício: não prometer que o comentário fica guardado
        return False
    p = Path(be.feedback_path()).resolve().parent
    while not p.exists() and p != p.parent:
        p = p.parent
    return os.access(p, os.W_OK)


app = create_app()
_state = app.state.backend   # `_state.cache_clear()` continua valendo para os testes do protótipo
