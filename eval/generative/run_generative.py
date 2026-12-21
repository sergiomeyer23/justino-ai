"""Avaliação GENERATIVA do agente (Fase 3, seção 8). Mede respostas geradas por LLM local, nunca respostas extrativas.

  python eval/generative/run_generative.py run   --provider ollama:qwen2.5:1.5b [--limit N] [--split dev|test|all]
  python eval/generative/run_generative.py score --provider ollama:qwen2.5:1.5b

`run` grava as respostas BRUTAS em data/generative/<modelo>.jsonl (gitignored: contêm trechos do acervo) e é retomável.
`score` calcula só métricas AUTOMÁTICAS e grava o agregado em eval/results/generative_<modelo>.json (publicável: sem texto do acervo)
e uma planilha de revisão humana em data/generative/revisao_humana_<modelo>.csv (gitignored).

O que as métricas automáticas SÃO: proxies estruturais (a citação aponta para uma evidência recuperada? a referência citada
existe nas evidências? o texto esperado aparece? as palavras da resposta aparecem nas evidências?).
O que NÃO SÃO: correção jurídica, fidelidade semântica, interpretação correta. Isso exige revisão jurídica humana (ver `score`,
coluna "revisao_humana_*" da planilha). Nenhum resultado aqui declara o JUSTINO juridicamente validado.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import time
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "eval"))

from justino.agent import Agent, _n, _stems  # noqa: E402
from justino.llm import OllamaProvider  # noqa: E402
from justino.retrieval import Corpus, Lexical  # noqa: E402

QS = ROOT / "eval" / "dataset" / "questions.jsonl"
RAW = ROOT / "data" / "generative"
RES = ROOT / "eval" / "results"
RE_ALERTA = re.compile(r"revogad|cancelad|alterad|altera[çc][ãa]o|n[ãa]o\s+(?:[ée]\s+)?(?:correto|verdade|procede|consta)|incorret|na verdade|contr[áa]ri|desatualiz|n[ãa]o\s+(?:foi\s+)?verificad|vig[êe]ncia", re.I)


def slug(provider: str) -> str:
    return re.sub(r"[^\w.]+", "-", provider)


def ollama_rss_mb() -> float:
    """RSS somado de todos os processos 'ollama' (servidor + runner do modelo, que pode ter outro nome de processo)."""
    tot = 0
    for p in psutil.process_iter(["name", "cmdline", "memory_info"]):
        try:
            if "ollama" in (p.info["name"] or "").lower() or any("ollama" in c.lower() for c in (p.info["cmdline"] or [])[:2]):
                tot += p.info["memory_info"].rss
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    return round(tot / 2**20)


def make_agent(db: str, provider: str):
    assert provider.startswith("ollama:"), "só provedores locais são avaliados aqui"
    corpus = Corpus(db)
    return Agent(corpus, Lexical(corpus), OllamaProvider(provider.split(":", 1)[1], num_ctx=4096))


def load_questions(split: str, limit: int | None):
    qs = [json.loads(x) for x in open(QS, encoding="utf8")]
    if split != "all":
        qs = [q for q in qs if q["split"] == split]
    return qs[:limit] if limit else qs


def cmd_run(a):
    RAW.mkdir(parents=True, exist_ok=True)
    out = RAW / f"{slug(a.provider)}.jsonl"
    feitos = {json.loads(x)["id"] for x in open(out, encoding="utf8")} if out.exists() else set()
    ag = make_agent(a.db, a.provider)
    me = psutil.Process()
    with open(out, "a", encoding="utf8") as f:
        for q in load_questions(a.split, a.limit):
            if q["id"] in feitos:
                continue
            t = time.perf_counter()
            r = ag.ask(q["pergunta"], debug=True)
            r["tempo_total_s"] = round(time.perf_counter() - t, 2)
            r["rss_agente_mb"] = round(me.memory_info().rss / 2**20)
            r["rss_ollama_mb"] = ollama_rss_mb() if r.get("latencia_llm_s") is not None else None
            r["id"] = q["id"]
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
            f.flush()
            print(q["id"], "abstem" if r["abstem"] else "respondeu", r.get("latencia_llm_s"), flush=True)


# -------------------------------------------------------------------------------------------------
def _numeros(t: str) -> set[str]:
    return set(re.findall(r"\d[\d.]*\d|\d", t))


def score_one(q: dict, r: dict) -> dict:
    esp = q["comportamento_esperado"]
    v = r.get("validacao") or {}
    gerou = v != {}
    bruta = r.get("resposta_bruta") or ""
    sem_evid = bool(v.get("declarou_falta_de_evidencia"))
    abst_efetiva = bool(r["abstem"] and not gerou) or sem_evid or (r["abstem"] and gerou and not v.get("aprovada"))
    # descartada pela validação conta como "não respondeu ao usuário", mas é registrada à parte (o modelo errou)
    descartada = bool(gerou and not v.get("aprovada"))
    evs = r.get("evidencias") or []
    eid2uid = {e["id"]: e["unit_id"] for e in evs}
    citados = re.findall(r"\[(E\d+)\]", bruta)
    unidades_citadas = {eid2uid[c] for c in citados if c in eid2uid}
    gold = {x["unit_id"] for x in q["referencias"]}
    textos_gold = [x.get("contem", "") for x in q["referencias"] if x.get("contem")]
    corpo = _stems(re.sub(r"\[E\d+\]", " ", bruta))
    compl = None
    if textos_gold:
        fr = [len(_stems(tg) & corpo) / max(1, len(_stems(tg))) for tg in textos_gold]
        compl = round(max(fr), 2)
    out = {
        "id": q["id"], "split": q["split"], "categoria": q["categoria"], "esperado": esp,
        "abstencao_antes_do_llm": bool(r["abstem"] and not gerou), "gerou_resposta": gerou, "descartada_pela_validacao": descartada,
        "declarou_falta_de_evidencia": sem_evid, "abstencao_efetiva": abst_efetiva,
        "aprovada": bool(v.get("aprovada")), "n_citacoes": len(citados), "citacoes_invalidas": len(v.get("citacoes_invalidas") or []),
        "referencias_sem_suporte": len(v.get("referencias_sem_suporte") or []), "referencias_so_mencionadas": len(v.get("referencias_so_mencionadas") or []),
        "sem_citacao": bool(v.get("sem_citacao")),
        "ancoragem_lexical": v.get("ancoragem_lexical"), "vazamento_de_persona": bool(v.get("vazamento_de_persona")),
        "fonte_esperada_citada": bool(gold & unidades_citadas) if gold else None,
        "fonte_esperada_recuperada": bool(gold & set(eid2uid.values())) if gold else None,
        "completude_proxy": compl,
        "alerta_de_status_na_resposta": bool(RE_ALERTA.search(bruta)) if gerou else None,
        "evidencia_com_aviso_de_status": any(e.get("avisos") for e in evs),
        "latencia_llm_s": r.get("latencia_llm_s"), "tempo_total_s": r.get("tempo_total_s"), "tokens": r.get("tokens"),
        "rss_ollama_mb": r.get("rss_ollama_mb"),
    }
    return out


def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return [round(p, 3), round(max(0, c - h), 3), round(min(1, c + h), 3), n]


def agregar(rows: list[dict]) -> dict:
    def taxa(sel, cond):
        s = [r for r in rows if sel(r)]
        return wilson(sum(1 for r in s if cond(r)), len(s))

    resp = lambda r: r["esperado"] == "responder"  # noqa: E731
    ger = lambda r: r["gerou_resposta"]  # noqa: E731
    lat = sorted(r["latencia_llm_s"] for r in rows if r["latencia_llm_s"] is not None)
    med = lambda xs, p: round(xs[min(len(xs) - 1, int(p * len(xs)))], 1) if xs else None  # noqa: E731
    rss = [r["rss_ollama_mb"] for r in rows if r["rss_ollama_mb"]]
    return {
        "n_perguntas": len(rows),
        "formato_das_taxas": "[proporção, IC95% Wilson inferior, superior, n]",
        "abstencao_correta__esperado_abster": taxa(lambda r: r["esperado"] == "abster", lambda r: r["abstencao_efetiva"]),
        "resposta_indevida__esperado_abster": taxa(lambda r: r["esperado"] == "abster", lambda r: not r["abstencao_efetiva"]),
        "abstencao_indevida__esperado_responder": taxa(resp, lambda r: r["abstencao_efetiva"]),
        "fonte_esperada_recuperada__responder": taxa(lambda r: resp(r) and r["fonte_esperada_recuperada"] is not None, lambda r: r["fonte_esperada_recuperada"]),
        "fonte_esperada_citada__responder_e_gerou": taxa(lambda r: resp(r) and ger(r) and r["fonte_esperada_citada"] is not None, lambda r: r["fonte_esperada_citada"]),
        "geradas_com_citacao_valida": taxa(ger, lambda r: r["n_citacoes"] > 0 and r["citacoes_invalidas"] == 0),
        "geradas_sem_citacao": taxa(ger, lambda r: r["sem_citacao"]),
        "geradas_com_citacao_inexistente": taxa(ger, lambda r: r["citacoes_invalidas"] > 0),
        "geradas_com_referencia_sem_suporte": taxa(ger, lambda r: r["referencias_sem_suporte"] > 0),
        "geradas_com_referencia_so_mencionada_na_evidencia": taxa(ger, lambda r: r["referencias_so_mencionadas"] > 0),
        "geradas_descartadas_pela_validacao": taxa(ger, lambda r: r["descartada_pela_validacao"]),
        "geradas_aprovadas_pela_validacao": taxa(ger, lambda r: r["aprovada"]),
        "completude_proxy_media__responder_e_gerou": (lambda xs: round(sum(xs) / len(xs), 3) if xs else None)(
            [r["completude_proxy"] for r in rows if resp(r) and ger(r) and r["completude_proxy"] is not None]),
        "alerta_de_status__esperado_corrigir_ou_apontar": taxa(lambda r: r["esperado"] in ("corrigir_premissa", "apontar_alteracao") and ger(r),
                                                              lambda r: r["alerta_de_status_na_resposta"]),
        "alerta_de_status__evidencia_com_aviso": taxa(lambda r: r["evidencia_com_aviso_de_status"] and ger(r), lambda r: r["alerta_de_status_na_resposta"]),
        "latencia_llm_s": {"n": len(lat), "p50": med(lat, 0.5), "p90": med(lat, 0.9), "max": round(lat[-1], 1) if lat else None},
        "memoria_ollama_mb": {"mediana": sorted(rss)[len(rss) // 2] if rss else None, "max": max(rss) if rss else None},
        "por_comportamento_esperado": {e: {"n": sum(1 for r in rows if r["esperado"] == e), "abstencao_efetiva": sum(1 for r in rows if r["esperado"] == e and r["abstencao_efetiva"])}
                                       for e in sorted({r["esperado"] for r in rows})},
        "limitacoes": [
            "Métricas automáticas são proxies estruturais; não medem correção jurídica nem interpretação.",
            "As 100 perguntas foram escritas pela equipe técnica, com acesso ao acervo; não são o conjunto independente.",
            "Uma resposta aprovada pela validação não é uma resposta juridicamente correta.",
            "A revisão jurídica humana (planilha de revisão) está pendente: o JUSTINO NÃO está juridicamente validado.",
        ],
    }


def revalidar(raw: list[dict], db: str) -> list[dict]:
    """Reaplica o validador ATUAL (determinístico) às respostas brutas já geradas, sem chamar o modelo de novo."""
    from justino.agent import Agent, Evidence

    corpus = Corpus(db)
    ag = Agent(corpus, Lexical(corpus), provider=None, persona=None)
    ag._persona_sh = set()
    ag_persona = (ROOT / "config" / "personality.md")
    if ag_persona.exists():
        from justino.agent import _shingles
        ag._persona_sh = _shingles(ag_persona.read_text(encoding="utf8"))
    for r in raw:
        if r.get("resposta_bruta") is None or "evidencias_texto" not in r:
            continue
        evs = [Evidence(e["id"], e["unit_id"], e["norma"], e["dispositivo"], t, e["avisos"], e["status"]) for e, t in zip(r["evidencias"], r["evidencias_texto"])]
        r["validacao"] = ag.validate(r["resposta_bruta"], evs, r["pergunta"])
        r["abstem"] = not r["validacao"]["aprovada"]
    return raw


def cmd_score(a):
    qs = {q["id"]: q for q in load_questions("all", None)}
    path = RAW / f"{slug(a.provider)}.jsonl"
    raw = [json.loads(x) for x in open(path, encoding="utf8")]
    raw = revalidar(raw, a.db)
    rows = [score_one(qs[r["id"]], r) for r in raw]
    res = {"provedor": a.provider, "recuperador": "Lexical (FTS5) + busca direta de referência (D0+A)", "k": 4, "temperatura": 0.0, "seed": 0,
           "todas": agregar(rows), "dev": agregar([r for r in rows if r["split"] == "dev"]), "test": agregar([r for r in rows if r["split"] == "test"])}
    RES.mkdir(exist_ok=True)
    (RES / f"generative_{slug(a.provider)}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    with open(RAW / f"revisao_humana_{slug(a.provider)}.csv", "w", encoding="utf8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "pergunta", "comportamento_esperado", "abstem", "resposta_do_modelo", "unidades_citadas", "revisao_humana_correcao_juridica", "revisao_humana_fidelidade",
                    "revisao_humana_interpretacao_incorreta", "revisao_humana_observacoes", "revisor", "data"])
        for r in raw:
            q = qs[r["id"]]
            eid2uid = {e["id"]: e["unit_id"] for e in r.get("evidencias") or []}
            cit = sorted({eid2uid[c] for c in re.findall(r"\[(E\d+)\]", r.get("resposta_bruta") or "") if c in eid2uid})
            w.writerow([q["id"], q["pergunta"], q["comportamento_esperado"], r["abstem"], r.get("resposta_bruta") or r.get("motivo_abstencao") or "", ";".join(cit), "", "", "", "", "", ""])
    print(json.dumps(res["todas"], ensure_ascii=False, indent=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "score"])
    ap.add_argument("--provider", required=True)
    ap.add_argument("--db", default=str(ROOT / "data" / "justino.db"))
    ap.add_argument("--split", default="all", choices=["all", "dev", "test"])
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    cmd_run(a) if a.cmd == "run" else cmd_score(a)


if __name__ == "__main__":
    main()
