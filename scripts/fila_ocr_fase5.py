"""Fila inteligente de OCR/revisão de ruído — Fase 5, tarefa 5.6.

Audita o ruído real do acervo federal novo (86 normas, texto digital do
normas.leg.br — quase sem OCR), mede frequência de aparição em busca nas
perguntas de avaliação existentes e gera a fila ordenada de revisão
(config/fila_ocr.json). Nenhum texto oficial é alterado: item da fila é
sinal para revisão humana com trilha (ver justino.ruido.registrar_correcao).

Amostra de medição (--coletar-amostra): busca na fonte oficial
(normas.leg.br, um pedido por vez com pausa) os trechos ruins conhecidos
e mede o erro por caractere do texto armazenado contra a fonte atual.
O resultado versionado (config/amostra_ocr_fase5.json) guarda âncoras,
hashes e CER — não o texto da lei. Sem a flag, usa a amostra já coletada.

Uso:
  .venv/bin/python scripts/fila_ocr_fase5.py                  # fila + JSON
  .venv/bin/python scripts/fila_ocr_fase5.py --coletar-amostra
  .venv/bin/python scripts/fila_ocr_fase5.py --md docs/phase5-5.6-ocr.md
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import re
import sqlite3
import sys
import time
from datetime import date, datetime
from zoneinfo import ZoneInfo
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts"))

from justino import ruido  # noqa: E402
from justino.advanced import Directed, Lexicon  # noqa: E402
from justino.ocr import SUSPECT_STOPWORD_RATIO, stopword_ratio, tesseract_version  # noqa: E402
from justino.retrieval import Corpus, Lexical  # noqa: E402

PESO_MINIMO_FILA = 2  # abaixo disso é cosmético (espaço antes de pontuação): conta, não enfileira

# Trechos ruins conhecidos, conferidos contra a fonte oficial. Âncoras são
# início/fim do trecho nos dois textos; o CER compara armazenado × fonte.
AMOSTRA = [
    {"unit_id": "BR-LEI-7357:cab", "numero": "7357",
     "ancora_inicio": "Capítulo I", "ancora_fim": "chancela mecânica",
     "motivo": "Lei do Cheque: 'Art . N' e aspas duplicadas; nenhum artigo reconhecido"},
    {"unit_id": "BR-DL-2848:art.196", "numero": "2848",
     "ancora_inicio": "Atentado contra a liberdade de trabalho",
     "ancora_fim": "durante certo período",
     "motivo": "Código Penal: 'Art. l97' caiu dentro do art. 196"},
    {"unit_id": "BR-LEI-9472:art.210", "numero": "9472",
     "ancora_inicio": "nº 9.074", "ancora_fim": "suas alterações",
     "motivo": "Lei 9.472: ano 'l995' com letra no lugar do dígito"},
]


def perguntas() -> list[str]:
    qs = []
    for l in open(RAIZ / "eval/dataset/fase5_parafrases.jsonl", encoding="utf8"):
        if l.strip():
            qs.append(json.loads(l)["pergunta"])
    for l in open(RAIZ / "eval/dataset/questions.jsonl", encoding="utf8"):
        if l.strip():
            qs.append(json.loads(l)["pergunta"])
    return qs


def esperadas() -> collections.Counter:
    c: collections.Counter = collections.Counter()
    for l in open(RAIZ / "eval/dataset/fase5_parafrases.jsonl", encoding="utf8"):
        if l.strip():
            c.update(json.loads(l)["unidades_esperadas"])
    for l in open(RAIZ / "eval/dataset/questions.jsonl", encoding="utf8"):
        if l.strip():
            c.update(r["unit_id"] for r in json.loads(l).get("referencias", []))
    return c


def frequencia_busca(db: str) -> collections.Counter:
    """Aparições no top-10 (A52: pesos+sinônimos+roteamento) nas 196 perguntas."""
    corpus = Corpus(db)
    buscador = Directed(Lexical(corpus, pesos=(3, 3, 2, 2, 1), lexicon=Lexicon.load()), corpus)
    c: collections.Counter = collections.Counter()
    for q in perguntas():
        c.update(h.unit_id for h in buscador.search(q, k=10))
    return c


def auditar(db: str) -> dict:
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    normas = {r["norm_id"]: dict(r) for r in con.execute("SELECT * FROM norms")}
    units = [dict(r) for r in con.execute(
        "SELECT unit_id,norm_id,kind,label,text FROM units")]
    artigos_por_norma = collections.Counter(
        u["norm_id"] for u in units if u["kind"] == "artigo")
    por_detector: dict[str, dict] = {
        nome: {"peso": peso, "descricao": desc, "unidades": 0, "ocorrencias": 0,
               "normas": collections.Counter()}
        for nome, (_p, peso, desc) in ruido.DETECTORES.items()}
    freq, esp = frequencia_busca(db), esperadas()
    fila, suspeitos_total, stopword_baixo = [], 0, []
    for u in units:
        achados = ruido.detectar(u["text"])
        for a in achados:
            d = por_detector[a["detector"]]
            d["unidades"] += 1
            d["ocorrencias"] += a["ocorrencias"]
            d["normas"][u["norm_id"]] += a["ocorrencias"]
        susp = ruido.numeros_suspeitos(u["text"])
        suspeitos_total += len(susp)
        if len(u["text"]) > 2000 and stopword_ratio(u["text"]) < SUSPECT_STOPWORD_RATIO:
            stopword_baixo.append(u["unit_id"])
        sem_artigos = artigos_por_norma[u["norm_id"]] == 0
        relevantes = [a for a in achados if a["peso"] >= PESO_MINIMO_FILA]
        if not relevantes and not sem_artigos:
            continue
        norma = normas[u["norm_id"]]
        score = ruido.pontuar(
            achados=relevantes, sem_artigos=sem_artigos, chars=len(u["text"]),
            aparicoes_busca=freq[u["unit_id"]],
            esperada_em_avaliacao=esp[u["unit_id"]], nivel=norma["nivel"] or 4,
            prazos_valores=ruido.contar_prazos_valores(u["text"]),
            numeros_suspeitos_qtd=len(susp))
        fila.append({
            "unit_id": u["unit_id"], "norm_id": u["norm_id"],
            "titulo": norma["titulo"], "rotulo": u["label"], "kind": u["kind"],
            "chars": len(u["text"]), "hash_texto": ruido.hash_texto(u["text"]),
            "sem_artigos_na_norma": sem_artigos,
            "achados": relevantes, "numeros_suspeitos": susp,
            "aparicoes_busca_top10": freq[u["unit_id"]],
            "esperada_em_avaliacao": esp[u["unit_id"]],
            "prazos_valores": ruido.contar_prazos_valores(u["text"]),
            "prioridade": score, "estado": "aguardando_revisao",
            "trilha": None,
        })
    fila.sort(key=lambda i: -i["prioridade"]["total"])
    for i, item in enumerate(fila, 1):
        item["posicao"] = i
    # marcador de conversão nos arquivos brutos (a ingestão já remove a linha)
    brutos = {}
    for p in sorted((RAIZ / "data/supplementary/legislation/federal-normas-leg").glob("*.md")):
        n = len(re.findall(r"@@@", p.read_text(encoding="utf8", errors="replace")))
        if n:
            brutos[p.name] = n
    return {
        "gerado_em": datetime.now(ZoneInfo("America/Sao_Paulo")).date().isoformat(), "banco": db,
        "normas": len(normas), "unidades": len(units),
        "perguntas_busca": len(perguntas()),
        "por_detector": {k: {**v, "normas": dict(v["normas"].most_common())}
                         for k, v in por_detector.items()},
        "numeros_suspeitos_total": suspeitos_total,
        "unidades_stopword_baixo": stopword_baixo,
        "marcador_nos_arquivos_brutos": brutos,
        "normas_sem_artigos": [n for n in normas if artigos_por_norma[n] == 0],
        "fila": fila,
    }


def _trecho(texto: str, inicio: str, fim: str) -> str | None:
    i = texto.find(inicio)
    j = texto.find(fim, i) if i >= 0 else -1
    if i < 0 or j < i:
        return None
    return texto[i:j + len(fim)]


def coletar_amostra(db: str) -> dict:
    """Confere os trechos ruins contra a fonte oficial atual (normas.leg.br)."""
    import httpx
    from coletar_acervo import PAUSA, UA, escolher_encoding, html_para_texto, urn_lex

    catalogo = {n["numero"]: n for n in
                json.loads((RAIZ / "config/acervo_fontes.json").read_text(encoding="utf8"))["normas"]}
    con = sqlite3.connect(db)
    for var in ("NO_PROXY", "no_proxy"):
        if var in os.environ:
            os.environ[var] = ",".join(x for x in os.environ[var].split(",") if "[" not in x)
    itens = []
    with httpx.Client(headers=UA, follow_redirects=True, timeout=60) as c:
        for spec in AMOSTRA:
            norma = catalogo[spec["numero"]]
            urn = urn_lex(norma)
            item = {**spec, "urn": urn, "fonte": f"https://normas.leg.br/?urn={urn}",
                    "coletado_em": datetime.now(ZoneInfo("America/Sao_Paulo")).date().isoformat()}
            armazenado = con.execute("SELECT text FROM units WHERE unit_id=?",
                                     (spec["unit_id"],)).fetchone()
            trecho_local = _trecho(armazenado[0], spec["ancora_inicio"], spec["ancora_fim"]) \
                if armazenado else None
            try:
                meta = c.get("https://normas.leg.br/api/public/normas",
                             params={"urn": urn, "tipo_documento": "maior-detalhe"})
                meta.raise_for_status()
                enc = escolher_encoding(meta.json().get("encoding") or [])
                if not enc:
                    raise ValueError("sem texto publicado na fonte")
                item["versao_fonte"] = enc.get("name")
                r = c.get(enc["contentUrl"].replace("/api/binario/", "/api/public/binario/"),
                          timeout=120)
                r.raise_for_status()
                corpo_fonte = html_para_texto(r.content)
                trecho_fonte = _trecho(corpo_fonte, spec["ancora_inicio"], spec["ancora_fim"])
                if trecho_local is None or trecho_fonte is None:
                    item["erro"] = ("âncora não encontrada em "
                                    + ("armazenado" if trecho_local is None else "fonte"))
                else:
                    item["cer_armazenado_x_fonte"] = ruido.cer(trecho_fonte, trecho_local)
                    item["hash_trecho_armazenado"] = hashlib.sha256(
                        trecho_local.encode()).hexdigest()
                    item["hash_trecho_fonte"] = hashlib.sha256(
                        trecho_fonte.encode()).hexdigest()
                    item["fonte_tem_o_mesmo_ruido"] = bool(
                        ruido.detectar(trecho_fonte))
            except Exception as e:  # falha da fonte vira registro, não confirmação
                item["erro"] = str(e)
            itens.append(item)
            time.sleep(PAUSA)
    return {"coletado_em": datetime.now(ZoneInfo("America/Sao_Paulo")).date().isoformat(),
            "fonte": "normas.leg.br (Congresso Nacional), versão atual declarada pela fonte",
            "metodo": "CER (Levenshtein/chars da fonte) do trecho armazenado contra o "
                      "mesmo trecho na fonte oficial atual, espaços colapsados",
            "itens": itens}


def relatorio_md(a: dict, amostra: dict | None) -> str:
    L = ["# Fase 5 · Tarefa 5.6 — Fila inteligente de OCR", "",
         f"Gerado em {a['gerado_em']} por `scripts/fila_ocr_fase5.py` sobre "
         f"`{a['banco']}` ({a['normas']} normas, {a['unidades']} unidades). "
         "Fila versionada em `config/fila_ocr.json`; amostra em "
         "`config/amostra_ocr_fase5.json`.", "",
         "## O que a auditoria achou (e o que não achou)", "",
         "O acervo federal novo é texto digital do normas.leg.br: **quase não "
         "há OCR nele**. O ruído real é pequeno e concentrado; detector sem "
         "achado reporta zero, sem inventar ruído.", "",
         "| Detector | Peso | Unidades | Ocorrências | Normas |",
         "|---|---:|---:|---:|---|"]
    for nome, d in a["por_detector"].items():
        normas = ", ".join(f"{n} ({c})" for n, c in list(d["normas"].items())[:3]) or "—"
        L.append(f"| {nome} | {d['peso']} | {d['unidades']} | {d['ocorrencias']} | {normas} |")
    L += ["",
          f"- Números suspeitos (letra em prazo/valor/ano): **{a['numeros_suspeitos_total']}**.",
          f"- Unidades grandes com proporção de palavras-função abaixo do limiar "
          f"de suspeito do pipeline de OCR ({SUSPECT_STOPWORD_RATIO}): "
          f"**{len(a['unidades_stopword_baixo'])}**.",
          f"- Marcador `@@@` nos arquivos brutos: {len(a['marcador_nos_arquivos_brutos'])} "
          "arquivos (a linha de metadado já é removida na ingestão; no banco, zero).",
          f"- Normas sem nenhum artigo reconhecido: "
          f"{', '.join(a['normas_sem_artigos']) or 'nenhuma'}.",
          "- Espaço antes de pontuação é o achado mais comum e é cosmético "
          "(tabelas de valores): conta na auditoria, não entra na fila sozinho.",
          "", "## Fila ordenada", "",
          f"Prioridade = ruído (peso × ocorrências com teto, +50 sem artigos, "
          f"+5 unidade >20 mil chars) + 3×aparições no top-10 das "
          f"{a['perguntas_busca']} perguntas de avaliação (busca A52) + "
          "importância da norma + números/prazos/valores. Conta aberta por "
          "item no JSON.", "",
          "| # | Unidade | Prioridade | Achados | Busca top-10 | Esperada |",
          "|---:|---|---:|---|---:|---:|"]
    for i in a["fila"]:
        ach = ", ".join(f"{x['detector']}×{x['ocorrencias']}" for x in i["achados"]) or "sem artigos"
        L.append(f"| {i['posicao']} | {i['unit_id']} | {i['prioridade']['total']} | "
                 f"{ach} | {i['aparicoes_busca_top10']} | {i['esperada_em_avaliacao']} |")
    L += ["", "## Amostra conferida contra a fonte oficial", ""]
    if amostra:
        L += [f"Coletada em {amostra['coletado_em']} do normas.leg.br "
              "(um pedido por vez, com pausa). CER = erro por caractere do "
              "texto armazenado contra o mesmo trecho na fonte atual.", "",
              "| Unidade | Versão na fonte | CER | Distância/chars | Fonte tem o mesmo ruído |",
              "|---|---|---:|---|---|"]
        for it in amostra["itens"]:
            if "erro" in it:
                L.append(f"| {it['unit_id']} | erro: {it['erro']} | — | — | — |")
            else:
                cer = it["cer_armazenado_x_fonte"]
                L.append(f"| {it['unit_id']} | {it.get('versao_fonte')} | {cer['cer']} | "
                         f"{cer['distancia']}/{cer['chars_referencia']} | "
                         f"{'sim' if it['fonte_tem_o_mesmo_ruido'] else 'não'} |")
    else:
        L.append("Amostra ainda não coletada (`--coletar-amostra`).")
    L += ["", "## Decisão sobre motor de OCR", "",
          f"Tesseract neste ambiente: {tesseract_version() or 'não instalado'}. "
          "O pipeline existente (`src/justino/ocr.py`) já é Tesseract com "
          "confiança por palavra e nenhuma correção automática. A amostra "
          "acima mede o texto **armazenado** contra a fonte: onde a própria "
          "fonte oficial carrega o ruído, trocar de motor não conserta nada — "
          "o conserto é revisão com trilha ou segmentador que aceite a forma "
          "da fonte, decisão do item da fila, não troca automática. Segundo "
          "motor só faz sentido no acervo original municipal/estadual (OCR de "
          "verdade), que está fora deste clone: lá, a fila e os detectores "
          "deste módulo se aplicam iguais, e a decisão de motor exige a "
          "amostra transcrita daquelas páginas, que não temos aqui.", "",
          "## Limitações", "",
          "- O acervo original com OCR (municipal/estadual/súmulas) está na "
          "máquina do Sérgio, fora do clone: esta fila cobre só as 86 normas "
          "federais novas. Frequência em busca idem, só perguntas existentes.",
          "- Nenhum texto foi corrigido nesta tarefa. Correção exige item "
          "aprovado e trilha completa (original, fonte/motor, data, revisor) "
          "via `justino.ruido.registrar_correcao`.",
          "- Revisão jurídica continua pendente.", ""]
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", default="data/justino-fase5.db")
    ap.add_argument("--fila", default="config/fila_ocr.json")
    ap.add_argument("--amostra", default="config/amostra_ocr_fase5.json")
    ap.add_argument("--coletar-amostra", action="store_true")
    ap.add_argument("--md", default="")
    a = ap.parse_args()
    auditoria = auditar(a.db)
    Path(a.fila).write_text(json.dumps(auditoria, ensure_ascii=False, indent=1),
                            encoding="utf8")
    amostra = None
    if a.coletar_amostra:
        amostra = coletar_amostra(a.db)
        Path(a.amostra).write_text(json.dumps(amostra, ensure_ascii=False, indent=1),
                                   encoding="utf8")
    elif Path(a.amostra).exists():
        amostra = json.loads(Path(a.amostra).read_text(encoding="utf8"))
    if a.md:
        Path(a.md).write_text(relatorio_md(auditoria, amostra), encoding="utf8")
    print(json.dumps({
        "normas": auditoria["normas"], "unidades": auditoria["unidades"],
        "fila": len(auditoria["fila"]),
        "topo": [(i["unit_id"], i["prioridade"]["total"]) for i in auditoria["fila"][:5]],
        "amostra": [i.get("cer_armazenado_x_fonte", i.get("erro"))
                    for i in (amostra or {}).get("itens", [])],
    }, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
