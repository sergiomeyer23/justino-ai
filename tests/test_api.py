import os

from fastapi.testclient import TestClient


def test_api_search_and_abstention(corpus, tmp_path, monkeypatch):
    db = corpus.con.execute("PRAGMA database_list").fetchone()[2]
    monkeypatch.setenv("JUSTINO_DB", db)
    from justino import api

    api._state.cache_clear()
    c = TestClient(api.app)
    assert c.get("/health").json() == {"status": "ok"}
    r = c.get("/search", params={"q": "iluminação pública contribuição"}).json()
    assert r["resultados"][0]["unit_id"] == "CAS-LEI-1:art.1"
    a = c.get("/answer", params={"q": "O que diz a súmula 999 do STJ?"}).json()
    assert a["abstem"] is True and a["citacoes"] == []
    assert "não é parecer" in a["aviso"]
    assert c.get("/search", params={"q": "x"}).status_code == 422
