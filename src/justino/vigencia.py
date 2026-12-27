"""Vigência versionada por dispositivo (Fase 5, tarefa 5.5).

Estado por dispositivo, com prova registrada — nunca por presença no acervo:

- `confirmada`: texto armazenado é byte a byte (após normalização de linhas)
  igual ao texto que a fonte oficial declara atual (Compilação Monovigente
  do normas.leg.br), com fonte, hash e data de verificação registrados, e
  sem revogação total registrada na fonte de cruzamento (Senado).
- `divergencia_aguardando_revisao`: a fonte oficial hoje entrega texto
  diferente do armazenado. O texto do acervo NUNCA é alterado sozinho;
  a divergência vira fila de revisão humana.
- `revogada`: revogação total registrada na fonte oficial, ou dispositivo
  marcado revogado no próprio texto compilado. Redação antiga nunca é
  tratada como vigente.
- `nao_verificada`: todo o resto — inclusive norma cuja fonte só oferece a
  publicação original (alterações posteriores não consolidadas) e norma cuja
  verificação falhou. Falha de fonte nunca vira confirmação.

Limitação permanente: revogação tácita e interpretação não são detectadas
por este mecanismo. Confirmada quer dizer "o texto confere com a compilação
atual da fonte na data registrada", não "validado juridicamente".
"""
from __future__ import annotations

import hashlib
import json
import sqlite3

ESTADOS = ("confirmada", "nao_verificada", "divergencia_aguardando_revisao", "revogada")

DDL = """
CREATE TABLE IF NOT EXISTS vigencia_norma(
  norm_id TEXT PRIMARY KEY,
  urn TEXT,
  versao_texto TEXT,               -- nome da versão na fonte (ex.: Compilação Monovigente...)
  estado TEXT NOT NULL,            -- um de ESTADOS
  fonte TEXT,                      -- fonte consultada (URL oficial)
  hash_armazenado TEXT,            -- SHA-256 do texto normalizado no acervo
  hash_fonte TEXT,                 -- SHA-256 do texto normalizado entregue pela fonte
  verificado_em TEXT,              -- data ISO da verificação
  revogacao_total TEXT,            -- JSON: atos de revogação total registrados (cruzamento)
  observacao TEXT
);
CREATE TABLE IF NOT EXISTS vigencia_dispositivo(
  unit_id TEXT PRIMARY KEY,
  norm_id TEXT NOT NULL,
  urn TEXT,
  versao_texto TEXT,
  vigencia_inicio TEXT,            -- conhecido ou NULL (não chutado)
  vigencia_fim TEXT,               -- conhecido ou NULL
  ato_alterou TEXT,
  ato_revogou TEXT,
  estado TEXT NOT NULL,
  fonte TEXT,
  hash_texto TEXT,                 -- SHA-256 do texto da unidade no acervo
  verificado_em TEXT,
  observacao TEXT
);
"""


def decidir_estado(*, fonte_ok: bool, hash_igual: bool | None, versao_atual: bool,
                   revogacao_total: bool) -> tuple[str, str]:
    """Decisão pura do estado de uma norma. Devolve (estado, motivo)."""
    if revogacao_total:
        return "revogada", "revogação total registrada na fonte oficial de cruzamento"
    if not fonte_ok or hash_igual is None:
        return "nao_verificada", "verificação não concluída (fonte falhou ou texto indisponível)"
    if not hash_igual:
        return "divergencia_aguardando_revisao", "texto da fonte oficial difere do texto armazenado"
    if not versao_atual:
        return ("nao_verificada",
                "texto confere com a publicação original, mas a fonte não oferece compilação "
                "atual; alterações posteriores podem não estar incorporadas")
    return "confirmada", "texto idêntico à compilação atual da fonte oficial na data da verificação"


def _sem_prova(reg: dict) -> bool:
    return not (reg.get("fonte") and reg.get("hash_fonte") and reg.get("verificado_em"))


def aplicar(con: sqlite3.Connection, registro: dict) -> dict:
    """Grava vigencia_norma/vigencia_dispositivo e espelha em norm_status/unit_status.

    `registro`: {"normas": {norm_id: {...}}} como gerado por
    scripts/verificar_vigencia.py. Idempotente; não altera texto algum.
    Confirmada sem fonte+hash+data é rebaixada para nao_verificada aqui,
    mesmo que o registro diga o contrário.
    """
    from .integrity import DDL as DDL_NORM, DDL_UNIT

    con.executescript(DDL)
    con.executescript(DDL_NORM)
    con.executescript(DDL_UNIT)
    normas_reg = registro.get("normas", {})
    contagem: dict[str, int] = {}
    contagem_disp: dict[str, int] = {}
    for norm_id, titulo, esfera in con.execute("SELECT norm_id,titulo,esfera FROM norms").fetchall():
        reg = normas_reg.get(norm_id) or {}
        estado = reg.get("estado") or "nao_verificada"
        obs = reg.get("observacao") or ("sem registro de verificação" if not reg else None)
        if estado == "confirmada" and _sem_prova(reg):
            estado, obs = "nao_verificada", "registro sem fonte/hash/data: confirmação recusada"
        if estado not in ESTADOS:
            estado, obs = "nao_verificada", f"estado desconhecido no registro: {estado!r}"
        con.execute("INSERT OR REPLACE INTO vigencia_norma VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (norm_id, reg.get("urn"), reg.get("versao_texto"), estado, reg.get("fonte"),
                     reg.get("hash_armazenado"), reg.get("hash_fonte"), reg.get("verificado_em"),
                     json.dumps(reg.get("revogacao_total") or [], ensure_ascii=False), obs))
        contagem[estado] = contagem.get(estado, 0) + 1

        units = con.execute("SELECT unit_id,situacao,text FROM units WHERE norm_id=?", (norm_id,)).fetchall()
        n_revogadas = 0
        for unit_id, situacao, texto in units:
            if estado == "revogada":
                d_estado, d_obs, ato_rev = "revogada", obs, reg.get("ato_revogou")
            elif situacao == "revogado_marcado":
                d_estado = "revogada"
                d_obs = "dispositivo marcado revogado no texto do acervo"
                ato_rev = None
            else:
                d_estado, d_obs, ato_rev = estado, obs, None
            if d_estado == "revogada":
                n_revogadas += 1
            con.execute("INSERT OR REPLACE INTO vigencia_dispositivo VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (unit_id, norm_id, reg.get("urn"), reg.get("versao_texto"),
                         reg.get("vigencia_inicio"), reg.get("vigencia_fim") if d_estado == "revogada" else None,
                         reg.get("ato_alterou"), ato_rev, d_estado, reg.get("fonte"),
                         hashlib.sha256((texto or "").encode("utf8")).hexdigest(),
                         reg.get("verificado_em"), d_obs))
            contagem_disp[d_estado] = contagem_disp.get(d_estado, 0) + 1
            # espelho unit_status só onde o dispositivo difere da norma
            if d_estado == "revogada" and estado != "revogada":
                con.execute("INSERT OR REPLACE INTO unit_status VALUES(?,?,?,?,?,?)",
                            (unit_id, "revogada", "revogada", reg.get("fonte"), reg.get("verificado_em"), d_obs))
            else:
                con.execute("DELETE FROM unit_status WHERE unit_id=? AND classe='revogada' AND observacao=?",
                            (unit_id, "dispositivo marcado revogado no texto do acervo"))

        # espelho norm_status (classe de exibição existente)
        if estado == "revogada":
            classe, vigencia = "revogada", "revogada"
        elif estado == "confirmada":
            classe = "parcialmente_revogada" if n_revogadas else "vigente_confirmada"
            vigencia = "vigente_confirmada"
        else:
            classe, vigencia = "vigencia_nao_verificada", "nao_verificada"
        marc = {}
        if estado == "divergencia_aguardando_revisao":
            marc["divergencia_fonte"] = obs or "texto da fonte difere do armazenado; aguardando revisão"
        if n_revogadas and estado == "confirmada":
            marc["parcialmente_revogada"] = f"{n_revogadas} dispositivos marcados revogados no texto compilado"
        desc = {
            "vigente_confirmada": f"Texto idêntico à compilação atual da fonte oficial, verificado em {reg.get('verificado_em')}.",
            "parcialmente_revogada": f"Texto idêntico à compilação atual da fonte oficial, verificado em {reg.get('verificado_em')}, com dispositivos revogados; confira o dispositivo.",
            "revogada": "Revogada segundo a fonte oficial; não use como regra em vigor.",
            "vigencia_nao_verificada": "Presente no acervo; vigência NÃO verificada em fonte oficial."
            + (f" {obs}" if estado == "divergencia_aguardando_revisao" and obs else ""),
        }[classe]
        con.execute("INSERT OR REPLACE INTO norm_status VALUES(?,?,?,?,?,?,?,?,?)",
                    (norm_id, "integral", vigencia, classe, json.dumps(marc, ensure_ascii=False),
                     desc, reg.get("fonte"), reg.get("verificado_em"), obs))
    con.commit()
    return {"normas": contagem, "dispositivos": contagem_disp}


def estado_dispositivo(con: sqlite3.Connection, unit_id: str) -> dict | None:
    """Registro de vigência do dispositivo, ou None em banco sem a tabela (antigo)."""
    try:
        r = con.execute(
            "SELECT estado,urn,versao_texto,fonte,hash_texto,verificado_em,observacao,"
            "vigencia_inicio,vigencia_fim,ato_alterou,ato_revogou "
            "FROM vigencia_dispositivo WHERE unit_id=?", (unit_id,)).fetchone()
    except sqlite3.OperationalError:
        return None
    if not r:
        return None
    chaves = ("estado", "urn", "versao_texto", "fonte", "hash_texto", "verificado_em",
              "observacao", "vigencia_inicio", "vigencia_fim", "ato_alterou", "ato_revogou")
    return dict(zip(chaves, r))
