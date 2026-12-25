"""Coletor do acervo: URN Lex, escolha da versão vigente e limpeza do HTML oficial."""
import importlib.util
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("coletar_acervo", RAIZ / "scripts" / "coletar_acervo.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def test_urn_lex_por_tipo():
    assert mod.urn_lex({"tipo": "Lei Ordinária", "numero": "8078", "data": "1990-09-11"}) == \
        "urn:lex:br:federal:lei:1990-09-11;8078"
    assert mod.urn_lex({"tipo": "Lei Complementar", "numero": "123", "data": "2006-12-14"}) == \
        "urn:lex:br:federal:lei.complementar:2006-12-14;123"
    assert mod.urn_lex({"tipo": "Decreto-Lei", "numero": "5452", "data": "1943-05-01"}) == \
        "urn:lex:br:federal:decreto.lei:1943-05-01;5452"


def test_escolhe_compilacao_vigente():
    enc = [{"name": "Publicação Original", "contentUrl": "https://x/1"},
           {"name": "Compilação Monovigente na CD", "contentUrl": "https://x/2"}]
    assert mod.escolher_encoding(enc)["contentUrl"] == "https://x/2"
    assert mod.escolher_encoding([{"name": "Original", "contentUrl": "https://x/1"}])["contentUrl"] == "https://x/1"
    assert mod.escolher_encoding([]) is None


def test_html_para_texto_limpa_e_preserva_artigos():
    bruto = "<html><head><style>x{}</style></head><body><p>Art. 1º Texto &amp; teste.</p><p>Art. 2º Outro.</p></body></html>".encode()
    assert mod.html_para_texto(bruto) == "Art. 1º Texto & teste.\nArt. 2º Outro."


def test_catalogo_tem_normas_prioritarias_e_exclusoes():
    cat = json.loads((RAIZ / "config" / "acervo_fontes.json").read_text(encoding="utf8"))
    numeros = {n["numero"] for n in cat["normas"]}
    # lacunas apontadas na auditoria do acervo entram no catálogo
    assert {"14133", "11101", "8429", "4737"} <= numeros
    assert len(cat["normas"]) >= 80
    assert any("DataJud" in x["fonte"] for x in cat["fora_do_acervo_comercial"])
