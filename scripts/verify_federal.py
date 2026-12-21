"""Verifica normas federais do acervo na API de dados abertos do Senado (fonte oficial).

Para cada norma federal: busca o id, lê apelidos oficiais e as "vides" (relações com outras normas:
revogação, alteração, regulamentação), e grava um registro com data da consulta.
Não decide validade jurídica: só resume o que a fonte oficial registra.

Uso: python scripts/verify_federal.py --out config/verificacao_federal.json
"""
from __future__ import annotations

import argparse
import json
import re
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

import httpx

BASE = "https://legis.senado.leg.br/dadosabertos"
UA = {"User-Agent": "justino-ai-research/0.3 (verificacao de vigencia)", "Accept": "application/json"}

# norma do acervo -> (tipo na API, número, ano)
NORMAS = {
    "BR-DL-2848": ("DEL", "2848", "1940"), "BR-DL-3689": ("DEL", "3689", "1941"), "BR-DL-5452": ("DEL", "5452", "1943"),
    "BR-LC-123": ("LCP", "123", "2006"),
    "BR-LEI-10406": ("LEI", "10406", "2002"), "BR-LEI-10741": ("LEI", "10741", "2003"), "BR-LEI-11340": ("LEI", "11340", "2006"),
    "BR-LEI-12965": ("LEI", "12965", "2014"), "BR-LEI-13105": ("LEI", "13105", "2015"), "BR-LEI-13709": ("LEI", "13709", "2018"),
    "BR-LEI-13874": ("LEI", "13874", "2019"), "BR-LEI-5172": ("LEI", "5172", "1966"), "BR-LEI-8069": ("LEI", "8069", "1990"),
    "BR-LEI-8078": ("LEI", "8078", "1990"), "BR-LEI-8245": ("LEI", "8245", "1991"), "BR-LEI-9099": ("LEI", "9099", "1995"),
    "BR-LEI-9279": ("LEI", "9279", "1996"), "BR-LEI-9503": ("LEI", "9503", "1997"), "BR-LEI-9605": ("LEI", "9605", "1998"),
    "BR-LEI-9610": ("LEI", "9610", "1998"),
}


def get(c: httpx.Client, url: str, **params):
    for t in range(3):
        try:
            r = c.get(url, params=params, timeout=60)
            r.raise_for_status()
            return r.json()
        except (httpx.HTTPError, ValueError):
            time.sleep(2 * (t + 1))
    return None


def as_list(x):
    return x if isinstance(x, list) else ([x] if x else [])


def resumo_vides(vides: list) -> dict:
    """Resume as relações registradas pela fonte. Contagens por tipo; sem juízo de validade."""
    vide_tipos, item_tipos = Counter(), Counter()
    datas, rev_total = [], []
    for v in vides:
        com = (v.get("comentario") or "").strip() or "(sem comentário)"
        vide_tipos[com] += 1
        if re.search(r"revoga", com, re.I):
            rev_total.append({"por": v.get("nomeNormaPosterior"), "tipo": com})
        d = v.get("datAssinatura")
        if d and re.match(r"\d\d/\d\d/\d{4}$", d):
            datas.append(d[6:] + "-" + d[3:5] + "-" + d[:2])
        for i in as_list((v.get("itens") or {}).get("item")):
            item_tipos[(i.get("comentario") or "").strip() or "(sem comentário)"] += 1
    alt = sum(n for k, n in item_tipos.items() if k in ("Alteração", "Acréscimo", "Renumeração"))
    rev = sum(n for k, n in item_tipos.items() if k in ("Revogação", "Revogação de Parte do Texto", "Encerramento de Vigência"))
    return {"n_relacoes": len(vides), "dispositivos_alterados": alt, "dispositivos_revogados": rev,
            "revogacao_total_registrada": rev_total, "ultima_relacao_em": max(datas) if datas else None,
            "tipos_relacao": dict(vide_tipos.most_common()), "tipos_item": dict(item_tipos.most_common())}


TIPO_API = {"lei": "LEI", "lc": "LCP", "dl": "DEL", "ec": "EMC", "mp": "MPV"}
TIPO_ID = {"lei": "LEI", "lc": "LC", "dl": "DL", "ec": "EC", "mp": "MP"}


def consultar_citadas(lista_path: str, out_path: str):
    """Normas federais que o acervo só cita: guarda nome oficial, apelidos e relações (sem texto)."""
    lst = json.loads(Path(lista_path).read_text(encoding="utf8"))["normas"]
    out = {"fonte": f"{BASE} (Senado Federal, dados abertos)", "consultado_em": datetime.now().astimezone().isoformat(timespec="seconds"),
           "observacao": "normas NÃO presentes no acervo; só metadados oficiais (nome, apelido, relações). O texto delas não foi coletado.", "normas": {}}
    with httpx.Client(headers=UA) as c:
        for tipo, num, _k in lst:
            time.sleep(0.5)
            lista = get(c, f"{BASE}/legislacao/lista", tipo=TIPO_API[tipo], numero=num)
            docs = as_list(((lista or {}).get("ListaDocumento") or {}).get("documentos", {}).get("documento"))
            docs = [d for d in docs if d.get("numero") == num]
            nid = f"BR-{TIPO_ID[tipo]}-{num}"
            if len(docs) != 1:
                out["normas"][nid] = {"consulta": {"tipo": tipo, "numero": num}, "situacao_fonte": "nao_encontrada" if not docs else "ambigua_sem_ano", "n_resultados": len(docs)}
                continue
            d = docs[0]
            det = get(c, f"{BASE}/legislacao/{d['id']}")
            doc = as_list(((det or {}).get("DetalheDocumento") or {}).get("documentos", {}).get("documento"))
            doc = doc[0] if doc else {}
            vides = as_list((doc.get("vides") or {}).get("vide"))
            out["normas"][nid] = {"consulta": {"tipo": tipo, "numero": num}, "id_fonte": d["id"], "nome_oficial": d.get("normaNome"),
                                  "apelidos_oficiais": [x.strip() for x in (d.get("apelido") or "").split(",") if x.strip() and not re.match(r"^[A-Z]+-\d+-", x.strip())],
                                  "url_oficial": (doc.get("identificacao") or {}).get("urlDocumento"), "relacoes": resumo_vides(vides)}
            print(nid, out["normas"][nid]["nome_oficial"], out["normas"][nid]["apelidos_oficiais"], flush=True)
    Path(out_path).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf8")
    print("gravado", out_path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="config/verificacao_federal.json")
    ap.add_argument("--citadas", help="lista JSON de normas citadas e ausentes (ver config/normas_citadas_lista.json)")
    ap.add_argument("--out-citadas", default="config/normas_citadas.json")
    a = ap.parse_args()
    if a.citadas:
        return consultar_citadas(a.citadas, a.out_citadas)
    out = {"fonte": f"{BASE} (Senado Federal, dados abertos)", "consultado_em": datetime.now().astimezone().isoformat(timespec="seconds"), "normas": {}}
    with httpx.Client(headers=UA) as c:
        for nid, (tipo, num, ano) in NORMAS.items():
            time.sleep(0.5)
            reg = {"consulta": {"tipo": tipo, "numero": num, "ano": ano}}
            lista = get(c, f"{BASE}/legislacao/lista", tipo=tipo, numero=num, ano=ano)
            docs = as_list(((lista or {}).get("ListaDocumento") or {}).get("documentos", {}).get("documento"))
            docs = [d for d in docs if d.get("numero") == num and d.get("anoassinatura") == ano]
            if not docs:
                reg["situacao_fonte"] = "nao_encontrada_na_fonte"
                out["normas"][nid] = reg
                continue
            d = docs[0]
            det = get(c, f"{BASE}/legislacao/{d['id']}")
            doc = as_list(((det or {}).get("DetalheDocumento") or {}).get("documentos", {}).get("documento"))
            doc = doc[0] if doc else {}
            ident = doc.get("identificacao", {})
            vides = as_list((doc.get("vides") or {}).get("vide"))
            pubs = as_list((doc.get("publicacoes") or {}).get("publicacao"))
            reg.update({
                "id_fonte": d["id"], "nome_oficial": d.get("normaNome"), "apelidos_oficiais": [x.strip() for x in (d.get("apelido") or "").split(",") if x.strip() and not re.match(r"^[A-Z]+-\d+-", x.strip())],
                "url_oficial": ident.get("urlDocumento"),
                "publicacao_original": next((p.get("fonte") for p in pubs if p.get("tipo") == "PUB"), None),
                "relacoes": resumo_vides(vides),
            })
            out["normas"][nid] = reg
            r = reg["relacoes"]; print(nid, r["n_relacoes"], "rel;", r["dispositivos_alterados"], "alt;", r["dispositivos_revogados"], "rev; total:", r["revogacao_total_registrada"], "; ult:", r["ultima_relacao_em"], flush=True)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf8")
    print("gravado", a.out)


if __name__ == "__main__":
    main()
