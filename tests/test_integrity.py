"""Nenhuma norma é 'vigente' por estar no acervo; o resto é consequência de evidência registrada."""
from justino import segment as seg
from justino.integrity import CLASSES, apply_to_db, classify, unit_class


def norm(nid="X", esfera="municipal", **kw):
    return seg.Norm(nid, f"Norma {nid}", "Lei Ordinária", esfera, 4, "t", baixado_em=kw.pop("baixado_em", "2026-10-13"), **kw)


VERIF = {"id_fonte": "123", "consultado_em": "2026-12-21T10:00:00-03:00",
         "relacoes": {"n_relacoes": 5, "dispositivos_alterados": 3, "dispositivos_revogados": 0, "revogacao_total_registrada": [], "ultima_relacao_em": "2026-01-01"}}


def test_sem_verificacao_e_vigencia_nao_verificada():
    r = classify(norm())
    assert r["vigencia"] == "nao_verificada" and r["classe"] == "vigencia_nao_verificada"
    assert r["fonte_verificacao"] is None and r["verificado_em"] is None


def test_vigente_confirmada_exige_fonte_e_data():
    r = classify(norm(esfera="federal"), VERIF)
    assert r["vigencia"] == "vigente_confirmada" and r["fonte_verificacao"] and r["verificado_em"] == "2026-12-21"
    assert r["classe"] == "alterada"          # vigente, com dispositivos alterados (a descrição diz que segue em vigor)
    assert "Em vigor" in r["descricao"]


def test_parcialmente_revogada_tem_precedencia_sobre_alterada():
    v = {**VERIF, "relacoes": {**VERIF["relacoes"], "dispositivos_revogados": 2}}
    assert classify(norm(esfera="federal"), v)["classe"] == "parcialmente_revogada"


def test_revogacao_total_registrada_vira_revogada():
    v = {**VERIF, "relacoes": {**VERIF["relacoes"], "revogacao_total_registrada": [{"id": 1}]}}
    assert classify(norm(esfera="federal"), v)["classe"] == "revogada"


def test_norma_marcada_revogada_na_fonte():
    r = classify(norm(revogada="sim"))
    assert r["classe"] == "revogada" and "fonte" in r["fonte_verificacao"]


def test_documento_incompleto_nao_e_vigente_mesmo_se_verificado():
    r = classify(norm(extra={"sem_texto_integral": True}), VERIF)
    assert r["presenca"] == "parcial" and r["classe"] == "documento_incompleto"


def test_ocr_com_falha_e_parcial_e_pagina_duvidosa_vira_marcador():
    r = classify(norm(extra={"ocr": {"completo": False}}))
    assert r["presenca"] == "parcial"
    r = classify(norm(extra={"ocr": {"completo": True, "paginas_revisar": [2]}}))
    assert r["presenca"] == "integral" and "transcricao_a_revisar" in r["marcadores"]


def test_texto_baixado_antes_da_ultima_alteracao_e_marcado_desatualizado():
    v = {**VERIF, "relacoes": {**VERIF["relacoes"], "ultima_relacao_em": "2026-12-09"}}
    r = classify(norm(esfera="federal"), v)
    assert "texto_possivelmente_desatualizado" in r["marcadores"] and "desatualizado" in r["descricao"]


def test_lom_com_emendas_posteriores_a_consolidacao():
    lom = norm("CAS-LOM-1990", versao_texto="PDF consolidado (cita emendas até a ELO 30/2023)")
    r = classify(lom, None, {29: "a", 30: "b", 31: "c", 32: "d"})
    assert "ELO 31" in r["marcadores"]["emendas_nao_consolidadas"] and "ELO 32" in r["marcadores"]["emendas_nao_consolidadas"]
    assert "ELO 30" not in r["marcadores"]["emendas_nao_consolidadas"].split("ainda")[0].split("até a ELO 30")[1]
    assert r["vigencia"] == "nao_verificada"


def test_classe_de_unidade_sumula_cancelada():
    assert unit_class("cancelada", ["cancelada_no_stj"]) == "sumula_cancelada"
    assert unit_class("vigente_sem_marca", ["alterada_no_stj"]) == "alterada"
    assert unit_class("vigente_sem_marca", []) is None


def test_tabela_norm_status_no_banco(corpus):
    import sqlite3
    from justino.ingest import write_db
    from tests.conftest import make_norms_units
    import tempfile, os
    norms, units = make_norms_units()
    with tempfile.TemporaryDirectory() as d:
        con = write_db(norms, units, os.path.join(d, "t.db"))
        counts = apply_to_db(con, norms, {"normas": {}})
        assert set(counts) <= set(CLASSES)
        # sem verificações, NENHUMA norma pode estar vigente_confirmada
        assert con.execute("SELECT COUNT(*) FROM norm_status WHERE vigencia='vigente_confirmada'").fetchone()[0] == 0
        assert con.execute("SELECT classe FROM norm_status WHERE norm_id='CAS-LEI-7001-2026'").fetchone()[0] == "documento_incompleto"
        con.close()


def test_unit_status_stj_stf():
    from justino.integrity import unit_status
    c = unit_status("STJ-SUM", "cancelada", ["cancelada_no_stj"])
    assert c["classe"] == "sumula_cancelada" and c["vigencia"] == "revogada"
    v = unit_status("STJ-SUM", "vigente_sem_marca", [])
    assert v["classe"] == "vigente_confirmada" and "antiga" in v["obs"]      # data de referência registrada
    sv = unit_status("STF-SV", "vigente_sem_marca", [])
    assert sv["classe"] == "vigencia_nao_verificada"                           # fonte secundária
    assert unit_status("BR-CF1988", "vigente_sem_marca", []) is None
    assert unit_status("BR-LEI-1", "revogado_marcado", [])["vigencia"] == "revogada"  # marca textual: protege contra citar dispositivo revogado; obs diz que é indício


def test_status_juridico_da_unidade_e_avisos(tmp_path):
    from conftest import make_norms_units
    from justino.answer import answer
    from justino.ingest import write_db
    from justino.integrity import apply_to_db, apply_unit_status, unit_legal_status, warnings_for
    from justino.retrieval import Corpus, Hit

    norms, units = make_norms_units()
    db = str(tmp_path / "s.db")
    con = write_db(norms, units, db)
    apply_to_db(con, norms, verif={"normas": {}})
    apply_unit_status(con)
    con.close()
    c = Corpus(db)
    st = unit_legal_status(c.con, "STJ-SUM:2")
    assert st["classe"] == "sumula_cancelada" and any("CANCELADA" in w for w in warnings_for(st))
    st = unit_legal_status(c.con, "FED-CF-1988:art.5")            # sem verificação registrada
    assert st["classe"] == "vigencia_nao_verificada" and st["nivel"] == "norma"
    assert any("não verificada" in w for w in warnings_for(st))
    r = answer(c, "Súmula 2", [Hit("STJ-SUM:2", 1.0)])
    assert r["citacoes"][0]["status_juridico"]["classe"] == "sumula_cancelada"
    assert any("CANCELADA" in a for a in r["citacoes"][0]["avisos"])
