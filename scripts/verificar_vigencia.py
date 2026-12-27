"""Verifica a vigência das normas federais do acervo novo contra a fonte oficial.

Fonte primária: normas.leg.br (Congresso) — metadados por URN LexML e texto
da versão que a fonte declara atual (Compilação Monovigente) ou, sem ela, da
publicação original. Cruzamento: Senado Federal Dados Abertos (relações/
vides, em especial revogação total). Um pedido por vez, com pausa; se a
fonte recusar ou falhar, registra a falha e a norma fica nao_verificada —
falha nunca vira confirmação.

O texto armazenado NUNCA é alterado: divergência vira fila de revisão
(config/fila_revisao_vigencia.json). O registro versionado
(config/vigencia_federal.json) guarda estado, URN, versão, hashes, fonte e
data por norma; `justino.vigencia.aplicar` grava isso no banco por
dispositivo.

Uso:
  .venv/bin/python scripts/verificar_vigencia.py                 # 86 normas
  .venv/bin/python scripts/verificar_vigencia.py --somente 8078,14133
  .venv/bin/python scripts/verificar_vigencia.py --aplicar data/justino-fase5.db
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
import time
from datetime import date, datetime
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts"))

from coletar_acervo import PAUSA, UA, escolher_encoding, html_para_texto, urn_lex  # noqa: E402
from ingerir_acervo_novo import _RE_LIXO, norm_id_de, parse_frontmatter_novo  # noqa: E402
from justino.vigencia import aplicar, decidir_estado  # noqa: E402
from verify_federal import BASE as SENADO, as_list, resumo_vides  # noqa: E402

DIR_ACERVO = RAIZ / "data/supplementary/legislation/federal-normas-leg"
TIPO_SENADO = {"Lei Ordinária": "LEI", "Lei Complementar": "LCP", "Decreto-Lei": "DEL"}


def normalizar(corpo: str) -> str:
    """Linhas não vazias sem metadado do documento-fonte: a régua do hash."""
    linhas = [ln.strip() for ln in corpo.split("\n")]
    return "\n".join(ln for ln in linhas if ln and not _RE_LIXO.search(ln))


def hash_texto(corpo: str) -> str:
    return hashlib.sha256(normalizar(corpo).encode("utf8")).hexdigest()


def corpo_armazenado(norm_id: str, arquivos: dict[str, Path]) -> str | None:
    p = arquivos.get(norm_id)
    if not p:
        return None
    linhas = p.read_text(encoding="utf8", errors="replace").split("\n")
    return "\n".join(linhas[1:])


def mapa_arquivos() -> dict[str, Path]:
    out = {}
    for p in sorted(DIR_ACERVO.glob("*.md")):
        primeira = p.read_text(encoding="utf8", errors="replace").split("\n", 1)[0]
        if primeira.startswith('titulo: "'):
            out[norm_id_de(parse_frontmatter_novo(primeira))[0]] = p
    return out


def cruzar_senado(c: httpx.Client, norma: dict) -> dict:
    """Relações registradas no Senado; erro vira registro, não exceção."""
    tipo = TIPO_SENADO.get(norma["tipo"])
    if not tipo:
        return {"situacao": "sem_cruzamento", "motivo": f"tipo {norma['tipo']} sem rota no Senado"}
    ano = norma["data"][:4]
    try:
        r = c.get(f"{SENADO}/legislacao/lista", params={"tipo": tipo, "numero": norma["numero"], "ano": ano}, timeout=60)
        r.raise_for_status()
        docs = as_list(((r.json() or {}).get("ListaDocumento") or {}).get("documentos", {}).get("documento"))
        docs = [d for d in docs if d.get("numero") == norma["numero"] and d.get("anoassinatura") == ano]
        if len(docs) != 1:
            return {"situacao": "nao_encontrada" if not docs else "ambigua", "n_resultados": len(docs)}
        r = c.get(f"{SENADO}/legislacao/{docs[0]['id']}", timeout=60)
        r.raise_for_status()
        doc = as_list(((r.json() or {}).get("DetalheDocumento") or {}).get("documentos", {}).get("documento"))
        vides = as_list(((doc[0] if doc else {}).get("vides") or {}).get("vide"))
        return {"situacao": "ok", "id_fonte": docs[0]["id"], "relacoes": resumo_vides(vides)}
    except (httpx.HTTPError, ValueError) as e:
        return {"situacao": "erro", "erro": str(e)}


SENADO_OK = True  # sonda única: se a fonte recusar (403), não martelar 86 vezes


def verificar(norma: dict, arquivos: dict[str, Path], c: httpx.Client, hoje: str) -> dict:
    global SENADO_OK
    nid, _ = norm_id_de({"tipo": norma["tipo"], "numero": norma["numero"]})
    urn = urn_lex(norma)
    reg: dict = {"titulo": norma["titulo"], "urn": urn, "fonte": f"https://normas.leg.br/?urn={urn}",
                 "verificado_em": hoje}
    corpo_local = corpo_armazenado(nid, arquivos)
    reg["hash_armazenado"] = hash_texto(corpo_local) if corpo_local is not None else None
    fonte_ok, hash_igual, versao_atual = False, None, False
    try:
        meta = c.get("https://normas.leg.br/api/public/normas",
                     params={"urn": urn, "tipo_documento": "maior-detalhe"}, timeout=60)
        meta.raise_for_status()
        dados = meta.json()
        enc = escolher_encoding(dados.get("encoding") or [])
        if not enc:
            raise ValueError("norma sem texto publicado no normas.leg.br")
        reg["versao_texto"] = enc.get("name")
        versao_atual = "compila" in (enc.get("name") or "").lower() or enc.get("version") == "Current"
        reg["versao_atual_na_fonte"] = versao_atual
        reg["data_modificacao_fonte"] = dados.get("dateModified") or dados.get("sdDatePublished")
        url_texto = enc["contentUrl"].replace("/api/binario/", "/api/public/binario/")
        r = c.get(url_texto, timeout=120)
        r.raise_for_status()
        corpo_fonte = html_para_texto(r.content)
        reg["hash_fonte"] = hash_texto(corpo_fonte)
        reg["chars_fonte"] = len(normalizar(corpo_fonte))
        reg["chars_armazenado"] = len(normalizar(corpo_local)) if corpo_local is not None else None
        fonte_ok = True
        hash_igual = reg["hash_fonte"] == reg["hash_armazenado"]
    except (httpx.HTTPError, ValueError, KeyError) as e:
        reg["erro_fonte"] = str(e)
    if SENADO_OK:
        senado = cruzar_senado(c, norma)
        if senado.get("situacao") == "erro":
            SENADO_OK = False
    else:
        senado = {"situacao": "indisponivel", "motivo": "fonte de cruzamento recusou a primeira consulta; sem insistir"}
    reg["senado"] = senado
    rev_total = (senado.get("relacoes") or {}).get("revogacao_total_registrada") or []
    reg["revogacao_total"] = rev_total
    estado, motivo = decidir_estado(fonte_ok=fonte_ok, hash_igual=hash_igual,
                                    versao_atual=versao_atual, revogacao_total=bool(rev_total))
    reg["estado"], reg["observacao"] = estado, motivo
    if senado.get("situacao") not in ("ok",):
        reg["observacao"] += f"; cruzamento Senado: {senado.get('situacao')}"
    return nid, reg


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--catalogo", default=str(RAIZ / "config/acervo_fontes.json"))
    ap.add_argument("--out", default=str(RAIZ / "config/vigencia_federal.json"))
    ap.add_argument("--fila", default=str(RAIZ / "config/fila_revisao_vigencia.json"))
    ap.add_argument("--somente", default="", help="números separados por vírgula")
    ap.add_argument("--pausa", type=float, default=PAUSA)
    ap.add_argument("--aplicar", metavar="DB", help="aplica o registro existente neste banco e sai")
    a = ap.parse_args()
    if a.aplicar:
        registro = json.loads(Path(a.out).read_text(encoding="utf8"))
        con = sqlite3.connect(a.aplicar)
        print(json.dumps(aplicar(con, registro), ensure_ascii=False, indent=1))
        return 0
    for var in ("NO_PROXY", "no_proxy"):
        if var in os.environ:
            os.environ[var] = ",".join(x for x in os.environ[var].split(",") if "[" not in x)
    normas = json.loads(Path(a.catalogo).read_text(encoding="utf8"))["normas"]
    if a.somente:
        alvo = {x.strip() for x in a.somente.split(",") if x.strip()}
        normas = [n for n in normas if n["numero"] in alvo]
    arquivos, hoje = mapa_arquivos(), date.today().isoformat()
    registro = {"fonte_primaria": "normas.leg.br (Congresso Nacional), API pública por URN LexML",
                "fonte_cruzamento": "Senado Federal, Dados Abertos (legis.senado.leg.br/dadosabertos)",
                "verificado_em": datetime.now().astimezone().isoformat(timespec="seconds"),
                "observacao": "confirmada = texto idêntico à compilação atual da fonte na data; "
                              "não detecta revogação tácita nem substitui revisão jurídica",
                "normas": {}}
    with httpx.Client(headers=UA, follow_redirects=True, timeout=60) as c:
        for norma in normas:
            nid, reg = verificar(norma, arquivos, c, hoje)
            registro["normas"][nid] = reg
            print(nid, reg["estado"], "|", (reg.get("versao_texto") or reg.get("erro_fonte") or "")[:70], flush=True)
            time.sleep(a.pausa)
    Path(a.out).write_text(json.dumps(registro, ensure_ascii=False, indent=1), encoding="utf8")
    fila = [{"norm_id": nid, "titulo": r["titulo"], "estado": r["estado"], "motivo": r["observacao"],
             "fonte": r["fonte"], "verificado_em": r["verificado_em"]}
            for nid, r in sorted(registro["normas"].items())
            if r["estado"] in ("divergencia_aguardando_revisao", "revogada")]
    Path(a.fila).write_text(json.dumps(
        {"gerada_em": registro["verificado_em"],
         "observacao": "divergência nunca altera o texto sozinha: revisão humana decide",
         "itens": fila}, ensure_ascii=False, indent=1), encoding="utf8")
    from collections import Counter
    print(json.dumps(Counter(r["estado"] for r in registro["normas"].values()), ensure_ascii=False))
    print("fila de revisão:", len(fila), "itens")
    return 0


if __name__ == "__main__":
    sys.exit(main())
