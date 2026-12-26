"""Presença de uma norma ou súmula citada na pergunta: o que o acervo realmente tem dela.

Categorias (`presenca`), explícitas e mutuamente exclusivas:
  integral           - a norma está no acervo com o texto completo;
  parcial            - está no acervo, mas incompleta (ex.: só a ementa, OCR com falha);
  apenas_mencionada  - NÃO está no acervo como documento, mas outros documentos a citam;
  ausente            - não está no acervo nem é citada por nenhum documento.
Separado disso, `status_juridico_conhecido` diz se a vigência foi verificada em fonte oficial
(`norm_status.classe != vigencia_nao_verificada`). "Estar no acervo" nunca implica "estar em vigor".

Uma norma só citada por outra NÃO tem seu conteúdo disponível: a menção prova que a norma existe
e é referida, não o que ela diz.
"""
from __future__ import annotations

import json
import re
import sqlite3
from collections import defaultdict
from dataclasses import dataclass, field

from . import refs as R


def _tipo_cls(tipo: str, titulo: str = "") -> str:
    t = R.fold(tipo or "")
    tt = R.fold(titulo or "")
    if "emenda a lei org" in t or "emenda a lei org" in tt:
        return "elo"
    if "emenda constitucional" in t:
        return "ec"
    if "complementar" in t:
        return "lc"
    if "decreto-lei" in t or "decreto lei" in t:
        return "dl"
    if t.startswith("decreto"):
        return "decreto"
    if "medida provisoria" in t:
        return "mp"
    if "constituicao" in t or t == "constituicao":
        return "cf"
    if t.startswith("lei"):
        return "lei"
    return t or "outra"


@dataclass
class Resolucao:
    referencia: str
    presenca: str                       # integral | parcial | apenas_mencionada | ausente
    norm_ids: list[str] = field(default_factory=list)
    classe_juridica: str | None = None  # norm_status.classe (None se não houver norm_status)
    status_juridico_conhecido: bool = False
    mencoes: list[dict] = field(default_factory=list)
    n_mencoes: int = 0
    ambigua: bool = False
    observacao: str = ""

    def as_dict(self) -> dict:
        return {"referencia": self.referencia, "presenca": self.presenca, "norm_ids": self.norm_ids,
                "classe_juridica": self.classe_juridica, "status_juridico_conhecido": self.status_juridico_conhecido,
                "n_mencoes": self.n_mencoes, "mencoes": self.mencoes, "ambigua": self.ambigua, "observacao": self.observacao}


class NormResolver:
    def __init__(self, con: sqlite3.Connection):
        self.con = con
        self.by_id: dict[str, dict] = {}
        self.index: dict[tuple[str, str], list[str]] = defaultdict(list)
        status: dict[str, tuple[str, str]] = {}
        try:
            for nid, pres, classe in con.execute("SELECT norm_id,presenca,classe FROM norm_status"):
                status[nid] = (pres, classe)
        except sqlite3.OperationalError:
            pass   # banco sem norm_status (ex.: corpus sintético simples)
        for nid, titulo, tipo, esfera, numero, data, extra in con.execute("SELECT norm_id,titulo,tipo,esfera,numero,data,extra FROM norms"):
            try:
                ex = json.loads(extra or "{}")
            except Exception:
                ex = {}
            pres, classe = status.get(nid, (None, None))
            if pres is None:
                pres = "parcial" if ex.get("sem_texto_integral") else "integral"
            cidade = next((R.fold(c) for c in R.MUNICIPIOS if esfera == "municipal" and R.fold(c) in R.fold(titulo)), None)
            d = {"norm_id": nid, "titulo": titulo, "esfera": esfera, "ano": (data or "")[:4] or None, "presenca": pres,
                 "classe": classe, "municipio": cidade}
            self.by_id[nid] = d
            cls = _tipo_cls(tipo, titulo)
            digits = re.match(r"\d+", (numero or "").replace(".", ""))
            digits = digits.group(0) if digits else None
            ano = None
            if not digits or not d["ano"]:
                for pn in R.parse_normas(titulo or ""):
                    if pn.numero:
                        digits = digits or pn.numero
                        ano = pn.ano
                        break
            if not d["ano"] and ano:
                d["ano"] = str(ano)
            if digits:
                self.index[(cls, digits.lstrip("0") or "0")].append(nid)

    # -- menções -------------------------------------------------------------------------------
    def mentions(self, ref: R.NormRef, limit: int = 5, scan: int = 400) -> tuple[int, list[dict]]:
        if not ref.numero:
            return 0, []
        d = ref.numero
        # index_text: coluna da baseline; sem o filtro, as colunas por campo da
        # Fase 5.2 (titulo etc.) gerariam menções falsas
        q = f'index_text : ("{d[:-3]} {d[-3:]}" OR "{d}")' if len(d) > 3 else f'index_text : "{d}"'
        rows = self.con.execute(
            "SELECT c.unit_id, c.text, n.titulo, n.norm_id FROM chunks_fts JOIN chunks c ON c.chunk_id=chunks_fts.rowid "
            "JOIN units u ON u.unit_id=c.unit_id JOIN norms n ON n.norm_id=u.norm_id WHERE chunks_fts MATCH ? LIMIT ?", (q, scan)).fetchall()
        seen, out = set(), []
        for uid, text, titulo, nid in rows:
            if uid in seen:
                continue
            for pn in R.parse_normas(text):
                # sem cidade escrita, a norma municipal citada é a da cidade de quem cita
                cidade = R.fold(pn.municipio) if pn.municipio else self.by_id.get(nid, {}).get("municipio")
                if ref.municipio and cidade and cidade != R.fold(ref.municipio):
                    continue
                if pn.numero and pn.numero.lstrip("0") == d.lstrip("0") and pn.tipo == ref.tipo \
                        and not (ref.esfera and pn.esfera and ref.esfera != pn.esfera) \
                        and not (ref.ano and pn.ano and ref.ano != pn.ano):
                    seen.add(uid)
                    a = max(0, pn.span[0] - 60)
                    out.append({"unit_id": uid, "norma_que_cita": titulo, "norm_id": nid, "trecho": re.sub(r"\s+", " ", text[a: pn.span[1] + 80]).strip()})
                    break
        return len(out), out[:limit]

    # -- resolução -----------------------------------------------------------------------------
    def resolve(self, ref: R.NormRef) -> Resolucao:
        rot = ref.rotulo()
        cands: list[str] = []
        if ref.norm_id:
            if ref.norm_id in self.by_id:
                cands = [ref.norm_id]
        elif ref.numero:
            cands = list(self.index.get((ref.tipo, ref.numero.lstrip("0") or "0"), []))
            if ref.esfera:
                cands = [c for c in cands if self.by_id[c]["esfera"] == ref.esfera]
            if ref.municipio:   # nunca entregar a lei de uma cidade como se fosse de outra
                cands = [c for c in cands if self.by_id[c]["municipio"] in (None, R.fold(ref.municipio))]
            if ref.ano:
                # ano da norma desconhecido no acervo NÃO confirma a correspondência, a menos que a
                # esfera tenha sido dita na pergunta (evita "LC 139/2011" federal virar a LC 139 municipal)
                cands = [c for c in cands if (self.by_id[c]["ano"] == str(ref.ano)) or (not self.by_id[c]["ano"] and ref.esfera)]
        if cands:
            infos = [self.by_id[c] for c in cands]
            best = sorted(infos, key=lambda i: 0 if i["presenca"] == "integral" else 1)[0]
            esferas = {i["esfera"] for i in infos}
            classe = best["classe"]
            return Resolucao(rot, best["presenca"], [i["norm_id"] for i in infos], classe,
                             classe not in (None, "vigencia_nao_verificada"), ambigua=len(esferas) > 1,
                             observacao=("o número existe em mais de uma esfera; informe se é federal, estadual ou municipal" if len(esferas) > 1 else ""))
        n, m = self.mentions(ref) if ref.numero else (0, [])
        if n:
            return Resolucao(rot, "apenas_mencionada", [], None, False, m, n,
                             observacao="a norma não está no acervo como documento; só é citada por outros documentos, então seu conteúdo não está disponível")
        return Resolucao(rot, "ausente", [], None, False, [], 0, observacao="não consta do acervo nem é citada por nenhum documento")


def sumula_presence(con: sqlite3.Connection, s: R.SumRef) -> Resolucao:
    rot = f"Súmula {'Vinculante ' if s.vinculante else ''}{s.numero}" + (f" do {s.orgao}" if s.orgao else "")
    if s.vinculante or s.orgao == "STF":
        if not s.vinculante:
            return Resolucao(rot, "ausente", observacao="do STF o acervo tem só as súmulas vinculantes, não as comuns")
        uid = f"STF-SV:{s.numero}"
    elif s.orgao in (None, "STJ"):
        uid = f"STJ-SUM:{s.numero}"
    else:
        return Resolucao(rot, "ausente", observacao=f"súmulas do {s.orgao} não estão no acervo")
    r = con.execute("SELECT situacao FROM units WHERE unit_id=?", (uid,)).fetchone()
    if not r:
        return Resolucao(rot, "ausente", observacao="número não consta do acervo")
    cancelada = r[0] == "cancelada"
    return Resolucao(rot, "integral", [uid], "sumula_cancelada" if cancelada else None, cancelada,
                     observacao="súmula CANCELADA na fonte oficial" if cancelada else "")
