"""Fase 5.5: vigência versionada — confirmação exige prova; divergência não altera texto."""
import sqlite3

from justino.integrity import unit_legal_status
from justino.vigencia import aplicar, decidir_estado, estado_dispositivo


def test_decisao_de_estado():
    assert decidir_estado(fonte_ok=True, hash_igual=True, versao_atual=True,
                          revogacao_total=False)[0] == "confirmada"
    assert decidir_estado(fonte_ok=True, hash_igual=False, versao_atual=True,
                          revogacao_total=False)[0] == "divergencia_aguardando_revisao"
    # texto igual ao original, sem compilação atual: não confirma
    assert decidir_estado(fonte_ok=True, hash_igual=True, versao_atual=False,
                          revogacao_total=False)[0] == "nao_verificada"
    # falha de fonte nunca confirma
    assert decidir_estado(fonte_ok=False, hash_igual=None, versao_atual=False,
                          revogacao_total=False)[0] == "nao_verificada"
    assert decidir_estado(fonte_ok=True, hash_igual=True, versao_atual=True,
                          revogacao_total=True)[0] == "revogada"


def _db():
    con = sqlite3.connect(":memory:")
    con.executescript("""
    CREATE TABLE norms(norm_id TEXT PRIMARY KEY,titulo TEXT,esfera TEXT);
    CREATE TABLE units(unit_id TEXT PRIMARY KEY,norm_id TEXT,situacao TEXT,text TEXT);
    INSERT INTO norms VALUES('BR-LEI-1','Lei Um','federal'),('BR-LEI-2','Lei Dois','federal'),
                             ('BR-LEI-3','Lei Três','federal');
    INSERT INTO units VALUES('BR-LEI-1:art.1','BR-LEI-1','vigente_sem_marca','Art. 1º texto um.'),
                             ('BR-LEI-1:art.2','BR-LEI-1','revogado_marcado','Art. 2º (Revogado).'),
                             ('BR-LEI-2:art.1','BR-LEI-2','vigente_sem_marca','Art. 1º texto dois.'),
                             ('BR-LEI-3:art.1','BR-LEI-3','vigente_sem_marca','Art. 1º texto três.');
    """)
    return con


def test_confirmada_sem_prova_e_recusada():
    con = _db()
    aplicar(con, {"normas": {"BR-LEI-1": {"estado": "confirmada"}}})  # sem fonte/hash/data
    assert estado_dispositivo(con, "BR-LEI-1:art.1")["estado"] == "nao_verificada"
    assert unit_legal_status(con, "BR-LEI-1:art.1")["classe"] == "vigencia_nao_verificada"


def test_confirmada_com_prova_e_dispositivo_revogado():
    con = _db()
    reg = {"estado": "confirmada", "fonte": "https://normas.leg.br/?urn=x", "hash_fonte": "abc",
           "hash_armazenado": "abc", "verificado_em": "2026-12-26", "urn": "urn:lex:x",
           "versao_texto": "Compilação Monovigente"}
    aplicar(con, {"normas": {"BR-LEI-1": reg}})
    assert estado_dispositivo(con, "BR-LEI-1:art.1")["estado"] == "confirmada"
    # dispositivo revogado nunca aparece como vigente, mesmo em norma confirmada
    assert estado_dispositivo(con, "BR-LEI-1:art.2")["estado"] == "revogada"
    assert unit_legal_status(con, "BR-LEI-1:art.2")["classe"] == "revogada"
    assert unit_legal_status(con, "BR-LEI-1:art.1")["classe"] == "parcialmente_revogada"


def test_divergencia_nao_altera_texto_nem_vira_selo():
    con = _db()
    antes = con.execute("SELECT text FROM units WHERE unit_id='BR-LEI-2:art.1'").fetchone()[0]
    aplicar(con, {"normas": {"BR-LEI-2": {"estado": "divergencia_aguardando_revisao",
                                           "fonte": "https://normas.leg.br/?urn=y",
                                           "hash_fonte": "novo", "hash_armazenado": "velho",
                                           "verificado_em": "2026-12-26",
                                           "observacao": "texto da fonte difere"}}})
    assert con.execute("SELECT text FROM units WHERE unit_id='BR-LEI-2:art.1'").fetchone()[0] == antes
    st = unit_legal_status(con, "BR-LEI-2:art.1")
    assert st["classe"] == "vigencia_nao_verificada" and "divergencia_fonte" in st["marcadores"]


def test_revogada_e_sem_registro():
    con = _db()
    aplicar(con, {"normas": {"BR-LEI-3": {"estado": "revogada", "fonte": "https://normas.leg.br/?urn=z",
                                           "verificado_em": "2026-12-26"}}})
    assert estado_dispositivo(con, "BR-LEI-3:art.1")["estado"] == "revogada"
    assert unit_legal_status(con, "BR-LEI-3:art.1")["classe"] == "revogada"
    # norma sem registro algum: nao_verificada, nunca confirmada
    assert estado_dispositivo(con, "BR-LEI-1:art.1")["estado"] == "nao_verificada"
