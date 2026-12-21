"""Integridade normativa: o que o acervo TEM de cada norma e o que se SABE sobre a vigência dela.

Duas perguntas separadas (misturá-las foi o erro mais fácil de cometer):

1. `presenca`  - o texto está no acervo?           integral | parcial
2. `vigencia`  - sabemos se está em vigor?          vigente_confirmada | revogada | nao_verificada
   + `marcadores` - fatos conhecidos que não dependem da verificação (alterada, parcialmente revogada,
     texto possivelmente desatualizado, transcrição a revisar, ...), cada um com a evidência.

`classe` é a UMA etiqueta de exibição, escolhida por precedência fixa (abaixo), entre as sete pedidas:
vigente_confirmada, revogada, parcialmente_revogada, alterada, vigencia_nao_verificada,
documento_incompleto, sumula_cancelada.

Regra central: NENHUMA norma é `vigente_confirmada` por estar no acervo. Isso exige uma verificação
registrada (fonte oficial + data). Sem ela, a classe é `vigencia_nao_verificada`.

Precedência de `classe` (a primeira que vale):
  revogada > sumula_cancelada > documento_incompleto > parcialmente_revogada > alterada
  > vigente_confirmada > vigencia_nao_verificada
Ex.: o Código Civil (verificado, com dispositivos revogados) é `parcialmente_revogada`; a descrição diz
que segue em vigor. Ex.: lei municipal só com ementa é `documento_incompleto`, mesmo se fosse vigente.
"""
from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

CLASSES = ("vigente_confirmada", "revogada", "parcialmente_revogada", "alterada",
           "vigencia_nao_verificada", "documento_incompleto", "sumula_cancelada")
PRECEDENCIA = ("revogada", "sumula_cancelada", "documento_incompleto", "parcialmente_revogada", "alterada",
               "vigente_confirmada", "vigencia_nao_verificada")

DDL = """
CREATE TABLE IF NOT EXISTS norm_status(
  norm_id TEXT PRIMARY KEY REFERENCES norms(norm_id),
  presenca TEXT NOT NULL,            -- integral | parcial
  vigencia TEXT NOT NULL,            -- vigente_confirmada | revogada | nao_verificada
  classe TEXT NOT NULL,              -- uma das sete (ver integrity.py)
  marcadores TEXT NOT NULL,          -- JSON {nome: evidência}
  descricao TEXT NOT NULL,
  fonte_verificacao TEXT,            -- só preenchida quando houve verificação
  verificado_em TEXT,
  observacao TEXT
);
"""


def load_verification(path: str | Path | None = None) -> dict:
    p = Path(path) if path else Path(__file__).resolve().parents[2] / "config" / "verificacao_federal.json"
    if not p.exists():
        return {"normas": {}}
    return json.loads(p.read_text(encoding="utf8"))


def _elo_number(versao: str) -> int | None:
    m = re.search(r"at[ée]\s+(?:a\s+)?ELO\s*(\d+)", versao or "", re.I)
    return int(m.group(1)) if m else None


def classify(norm, verif: dict | None = None, elos: dict[int, str] | None = None) -> dict:
    """Classifica UMA norma (objeto com norm_id, esfera, revogada, versao_texto, baixado_em, extra).

    `verif`: a entrada da norma em verificacao_federal.json (ou None).
    `elos`: {numero: norm_id} das emendas à Lei Orgânica presentes no acervo (para a LOM).
    """
    ex = norm.extra or {}
    marc: dict[str, str] = {}
    obs: list[str] = []
    ocr = ex.get("ocr") if isinstance(ex.get("ocr"), dict) else None

    # --- presença
    presenca = "integral"
    if ex.get("sem_texto_integral"):
        presenca = "parcial"
        obs.append("só a ementa do portal; o PDF não foi transcrito")
    if ocr and not ocr.get("completo", True):
        presenca = "parcial"
        obs.append("OCR terminou com erros em alguma página")
    if ocr and ocr.get("paginas_revisar"):
        marc["transcricao_a_revisar"] = f"páginas {ocr['paginas_revisar']} com confiança baixa ou escolha ambígua"
    if ex.get("ocr_ruidoso") or ex.get("ocr") is True:
        marc["texto_com_ruido_ocr"] = "texto vindo de OCR/camada de texto sem passar pelo pipeline de conferência"
    if ex.get("extrato_de_edicao"):
        marc["extrato_de_diario"] = "recorte automático de uma edição do Diário Oficial; conferir contra o PDF"
    if ex.get("compilado_com_redacoes_sobrepostas"):
        marc["redacoes_sobrepostas"] = "compilação traz mais de uma redação do mesmo dispositivo"

    # --- vigência: só com verificação registrada
    vigencia = "nao_verificada"
    fonte = verificado_em = None
    if (norm.revogada or "").strip().lower() in ("sim", "true", "1", "revogada"):
        vigencia = "revogada"
        fonte, verificado_em = f"marcação na fonte do texto ({norm.fonte or 'fonte do acervo'})", norm.baixado_em or None
    elif verif and verif.get("relacoes") is not None:
        r = verif["relacoes"]
        fonte = f"Senado Federal, Dados Abertos (legislacao/{verif.get('id_fonte')})"
        verificado_em = (verif.get("consultado_em") or "")[:10] or None
        if r.get("revogacao_total_registrada"):
            vigencia = "revogada"
        else:
            vigencia = "vigente_confirmada"
        if r.get("dispositivos_alterados"):
            marc["alterada"] = f"{r['dispositivos_alterados']} dispositivos com alteração registrada (Senado)"
        if r.get("dispositivos_revogados"):
            marc["parcialmente_revogada"] = f"{r['dispositivos_revogados']} dispositivos com revogação registrada (Senado)"
        ult = r.get("ultima_relacao_em")
        if ult and norm.baixado_em and ult > norm.baixado_em[:10]:
            marc["texto_possivelmente_desatualizado"] = f"há relação normativa em {ult}, depois do download do texto ({norm.baixado_em[:10]})"
    # súmulas: o status vem da unidade, não da coleção
    if norm.esfera == "tribunal":
        marc["status_por_unidade"] = "cada súmula tem situação própria (cancelada/alterada/aprovada); ver unit.situacao"

    # --- LOM: emendas posteriores à consolidação
    if "LOM" in norm.norm_id and elos:
        ate = _elo_number(norm.versao_texto)
        if ate is not None:
            post = sorted(n for n in elos if n > ate)
            if post:
                marc["emendas_nao_consolidadas"] = f"consolidação cita emendas até a ELO {ate}; no acervo há {', '.join(f'ELO {n}' for n in post)}, ainda não integradas ao texto consolidado"
        marc.setdefault("alterada", "Lei Orgânica já emendada (várias emendas à Lei Orgânica)")

    # --- fontes de marcação textual (apenas indício; não é verificação)
    if "alterada" not in marc and ex.get("altera"):
        marc["altera"] = f"altera {ex['altera']}"

    # --- classe de exibição (precedência fixa)
    cand = set()
    if vigencia == "revogada":
        cand.add("revogada")
    if presenca != "integral":
        cand.add("documento_incompleto")
    if "parcialmente_revogada" in marc:
        cand.add("parcialmente_revogada")
    if "alterada" in marc and vigencia == "vigente_confirmada":
        cand.add("alterada")
    if vigencia == "vigente_confirmada":
        cand.add("vigente_confirmada")
    classe = next((c for c in PRECEDENCIA if c in cand), "vigencia_nao_verificada")
    if classe == "sumula_cancelada":  # nunca sai daqui: é por unidade
        classe = "vigencia_nao_verificada"

    desc = {
        "vigente_confirmada": f"Em vigor segundo {fonte} em {verificado_em}; sem alterações registradas nos dispositivos.",
        "alterada": f"Em vigor segundo {fonte} em {verificado_em}, com dispositivos alterados.",
        "parcialmente_revogada": f"Em vigor segundo {fonte} em {verificado_em}, mas com dispositivos revogados; confira o dispositivo.",
        "revogada": "Revogada segundo " + (fonte or "a fonte") + ".",
        "documento_incompleto": "O acervo não tem o texto integral desta norma.",
        "vigencia_nao_verificada": "Presente no acervo; vigência NÃO verificada em fonte oficial.",
    }[classe]
    if "texto_possivelmente_desatualizado" in marc:
        desc += " O texto do acervo pode estar desatualizado."
    if "emendas_nao_consolidadas" in marc:
        desc += " Há emendas posteriores à consolidação."
    return {"norm_id": norm.norm_id, "presenca": presenca, "vigencia": vigencia, "classe": classe, "marcadores": marc,
            "descricao": desc, "fonte_verificacao": fonte, "verificado_em": verificado_em, "observacao": "; ".join(obs) or None}


def unit_class(situacao: str, flags: list[str]) -> str | None:
    """Classe de uma unidade quando difere da norma (hoje: súmulas e dispositivos revogados)."""
    if situacao == "cancelada" or "cancelada_no_stj" in flags:
        return "sumula_cancelada"
    if situacao == "revogado_marcado":
        return "revogada"
    if "alterada_no_stj" in flags:
        return "alterada"
    return None


def apply_to_db(con, norms: list, verif: dict | None = None) -> dict:
    """Cria e preenche `norm_status`. Idempotente. Devolve contagem por classe."""
    verif = verif if verif is not None else load_verification()
    con.executescript(DDL)
    elos = {}
    for n in norms:
        m = re.match(r"CAS-ELO-(\d+)$", n.norm_id)
        if m:
            elos[int(m.group(1))] = n.norm_id
    counts: dict[str, int] = {}
    for n in norms:
        entry = verif.get("normas", {}).get(n.norm_id)
        if entry is not None and "consultado_em" not in entry:
            entry = {**entry, "consultado_em": verif.get("consultado_em")}
        r = classify(n, entry, elos)
        con.execute("INSERT OR REPLACE INTO norm_status VALUES(?,?,?,?,?,?,?,?,?)",
                    (r["norm_id"], r["presenca"], r["vigencia"], r["classe"], json.dumps(r["marcadores"], ensure_ascii=False),
                     r["descricao"], r["fonte_verificacao"], r["verificado_em"], r["observacao"]))
        counts[r["classe"]] = counts.get(r["classe"], 0) + 1
    con.commit()
    return counts


DDL_UNIT = """
CREATE TABLE IF NOT EXISTS unit_status(
  unit_id TEXT PRIMARY KEY, classe TEXT NOT NULL, vigencia TEXT NOT NULL, fonte_verificacao TEXT, verificado_em TEXT, observacao TEXT);
"""
STJ_PDF_DATA = "2025-12-05"
STJ_PDF_DATA_BR = "05/12/2025"
# É o retrato de um PDF, não uma conferência feita hoje: o texto nunca diz "vigência conferida".
STJ_SEM_CANCELAMENTO = f"Sem cancelamento no PDF do STJ de {STJ_PDF_DATA_BR}"


def unit_status(norm_id: str, situacao: str, flags: list[str]) -> dict | None:
    """Status de uma unidade que difere do da norma: súmulas e dispositivos marcados.

    STJ: a fonte é o PDF oficial 'Enunciados' (STJ, 05/12/2025); súmula sem cancelamento
    nessa data = vigente_confirmada NAQUELA data (verificação antiga, ver observação).
    STF-SV: o status veio de compilação secundária (BNP/CNJ, 22/05/2025), não do STF => não verificada.
    """
    c = unit_class(situacao, flags)
    if norm_id == "STJ-SUM":
        if c == "sumula_cancelada":
            return dict(classe=c, vigencia="revogada", fonte=f"STJ, PDF oficial de Enunciados ({STJ_PDF_DATA})", em=STJ_PDF_DATA, obs="cancelada")
        return dict(classe=c or "vigente_confirmada", vigencia="vigente_confirmada", fonte=f"STJ, PDF oficial de Enunciados ({STJ_PDF_DATA})",
                    em=STJ_PDF_DATA, obs="verificação antiga: a súmula pode ter sido cancelada ou alterada depois desta data" + ("; alterada" if c == "alterada" else ""))
    if norm_id == "STF-SV":
        return dict(classe=c or "vigencia_nao_verificada", vigencia="nao_verificada", fonte="compilação secundária (BNP/CNJ, 22/05/2025); não é o site do STF",
                    em="2025-05-22", obs="status não confirmado na fonte oficial do STF")
    if c:
        return dict(classe=c, vigencia="revogada" if c == "revogada" else "nao_verificada", fonte="marcação textual no acervo", em=None,
                    obs="indício textual (ex.: '(Revogado)'), não verificação")
    return None


def apply_unit_status(con) -> dict:
    con.executescript(DDL_UNIT)
    out: dict[str, int] = {}
    for uid, nid, sit, fl in con.execute("SELECT unit_id,norm_id,situacao,flags FROM units").fetchall():
        r = unit_status(nid, sit, json.loads(fl or "[]"))
        if r:
            con.execute("INSERT OR REPLACE INTO unit_status VALUES(?,?,?,?,?,?)", (uid, r["classe"], r["vigencia"], r["fonte"], r["em"], r["obs"]))
            out[r["classe"]] = out.get(r["classe"], 0) + 1
    con.commit()
    return out


def unit_legal_status(con, unit_id: str) -> dict | None:
    """Status jurídico de uma unidade: o da própria unidade (súmula/dispositivo marcado) ou, se não houver, o da norma.

    Devolve None se o banco não tem as tabelas (banco antigo/sintético). Nunca promove nada a 'vigente' sem verificação.
    """
    try:
        r = con.execute("SELECT classe,vigencia,fonte_verificacao,verificado_em,observacao FROM unit_status WHERE unit_id=?", (unit_id,)).fetchone()
        if r:
            return {"nivel": "unidade", "classe": r[0], "vigencia": r[1], "fonte": r[2], "verificado_em": r[3], "observacao": r[4], "marcadores": {}}
        r = con.execute("SELECT s.classe,s.vigencia,s.fonte_verificacao,s.verificado_em,s.descricao,s.marcadores,s.presenca FROM norm_status s "
                        "JOIN units u ON u.norm_id=s.norm_id WHERE u.unit_id=?", (unit_id,)).fetchone()
    except sqlite3.OperationalError:
        return None
    if not r:
        return None
    return {"nivel": "norma", "classe": r[0], "vigencia": r[1], "fonte": r[2], "verificado_em": r[3], "observacao": r[4],
            "marcadores": json.loads(r[5] or "{}"), "presenca": r[6]}


AVISO_POR_CLASSE = {
    "revogada": "ATENÇÃO: norma/dispositivo REVOGADO; não use como regra em vigor.",
    "sumula_cancelada": "ATENÇÃO: súmula CANCELADA; não representa o entendimento atual.",
    "documento_incompleto": "O acervo não tem o texto integral desta norma; a resposta pode estar incompleta.",
    "parcialmente_revogada": "Norma com dispositivos revogados; confira o dispositivo.",
    "alterada": "Norma alterada; o texto do acervo pode não refletir a redação mais recente.",
    "vigencia_nao_verificada": "Vigência não verificada. Confirme na fonte oficial se ainda vale.",
}


def warnings_for(status: dict | None) -> list[str]:
    if not status:
        return []
    out = []
    if status["classe"] in AVISO_POR_CLASSE:
        out.append(AVISO_POR_CLASSE[status["classe"]])
    m = status.get("marcadores") or {}
    if "texto_possivelmente_desatualizado" in m:
        out.append("O texto no acervo pode estar desatualizado: " + m["texto_possivelmente_desatualizado"] + ".")
    if "emendas_nao_consolidadas" in m:
        out.append("Há emendas posteriores ao texto consolidado: " + m["emendas_nao_consolidadas"] + ".")
    if "transcricao_a_revisar" in m:
        out.append("Transcrição de OCR com trechos a revisar; confira o PDF original.")
    if status["classe"] == "vigente_confirmada" and status.get("nivel") == "unidade":   # hoje, só súmula do STJ
        out.append(f"{STJ_SEM_CANCELAMENTO}; pode ter mudado desde então.")
    elif status["classe"] == "vigente_confirmada" and status.get("verificado_em"):
        out.append(f"Vigência conferida em {status['verificado_em']} ({status.get('fonte')}); pode ter mudado desde então.")
    return out
