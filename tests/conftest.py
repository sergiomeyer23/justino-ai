import pytest

from justino import segment as seg
from justino.ingest import write_db
from justino.retrieval import Corpus


def make_norms_units():
    cf = seg.Norm("FED-CF-1988", "Constituição Federal de 1988 (FICTÍCIO DE TESTE)", "constituicao", "federal", 1, "t.md")
    lei = seg.Norm("CAS-LEI-1", "Lei Municipal 1/2000 sobre iluminação (teste)", "lei", "municipal", 4, "t.md")
    lei_rev = seg.Norm("FED-LEI-2", "Lei 2/2000 (teste)", "lei", "federal", 4, "t.md", revogada="sim")
    stj = seg.Norm("STJ-SUM", "Súmulas do STJ (teste)", "sumula", "tribunal", 9, "t.md")
    stf = seg.Norm("STF-SV", "Súmulas Vinculantes (teste)", "sumula", "tribunal", 9, "t.md")
    lei_inc = seg.Norm("CAS-LEI-7001-2026", "Lei Ordinária Municipal (Cascavel/PR) nº 7001/2026", "Lei Ordinária", "municipal", 4, "t.md", numero="7001", data="2026-03-01",
                       extra={"sem_texto_integral": True})
    lc = seg.Norm("CAS-LC-139", "Lei Complementar Municipal (Cascavel/PR) nº 139", "Lei Complementar", "municipal", 3, "t.md", numero="139", data="2026-01-10")
    cdc = seg.Norm("FED-LEI-8078", "Lei nº 8.078 de 11/09/1990", "Lei Ordinária", "federal", 4, "t.md", numero="8078", data="1990-09-11")
    norms = [cf, lei, lei_rev, stj, stf, lei_inc, lc, cdc]
    units = [
        seg.Unit("FED-CF-1988:art.5", "FED-CF-1988", "artigo", "Art. 5º", "", "Art. 5º Todos são iguais perante a lei, sem distinção de qualquer natureza."),
        seg.Unit("FED-CF-1988:art.6", "FED-CF-1988", "artigo", "Art. 6º", "", "Art. 6º São direitos sociais a educação, a saúde, a alimentação e o trabalho."),
        seg.Unit("CAS-LEI-1:art.1", "CAS-LEI-1", "artigo", "Art. 1º", "", "Art. 1º Fica instituída a contribuição para custeio da iluminação pública."),
        seg.Unit("FED-LEI-2:art.1", "FED-LEI-2", "artigo", "Art. 1º", "", "Art. 1º O prazo de prescrição é de cinco anos. (Redação dada pela Lei 9/2001)"),
        seg.Unit("FED-LEI-2:art.2", "FED-LEI-2", "artigo", "Art. 2º", "", "Art. 2º (Revogado pela Lei 9/2001)"),
        seg.Unit("CAS-LEI-1:art.2", "CAS-LEI-1", "artigo", "Art. 2º", "", "Art. 2º As contratações do Município observarão a Lei nº 14.133, de 1º de abril de 2021, e a Lei Complementar nº 139."),
        seg.Unit("CAS-LEI-7001-2026:ementa", "CAS-LEI-7001-2026", "ementa", "Ementa", "", "Institui o programa de coleta seletiva de resíduos."),
        seg.Unit("CAS-LC-139:art.1", "CAS-LC-139", "artigo", "Art. 1º", "", "Art. 1º Fica criado o conselho municipal de transporte."),
        seg.Unit("FED-LEI-8078:art.6", "FED-LEI-8078", "artigo", "Art. 6º", "", "Art. 6º São direitos básicos do consumidor a proteção da vida, saúde e segurança."),
        seg.Unit("STJ-SUM:1", "STJ-SUM", "sumula", "Súmula 1", "", "A prescrição intercorrente se aplica.", meta={"cancelada": False}),
        seg.Unit("STJ-SUM:2", "STJ-SUM", "sumula", "Súmula 2", "", "Enunciado antigo cancelado.", meta={"cancelada": True}),
        seg.Unit("STF-SV:1", "STF-SV", "sumula", "Súmula Vinculante 1", "", "Ofende a garantia constitucional do ato jurídico perfeito.", meta={"vinculante": True}),
    ]
    return norms, units


@pytest.fixture(scope="session")
def corpus(tmp_path_factory):
    db = str(tmp_path_factory.mktemp("db") / "t.db")
    norms, units = make_norms_units()
    write_db(norms, units, db).close()
    return Corpus(db)


@pytest.fixture(scope="module")
def acervo_privado(request):
    """Identifica a coleção original pela abrangência, sem testar o resultado esperado."""
    import sqlite3
    from contextlib import closing
    from pathlib import Path

    db = Path(request.module.DB)
    if not db.is_file():
        pytest.skip("acervo privado ausente (sem banco local)")
    with closing(sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)) as con:
        if not con.execute("SELECT 1 FROM norms WHERE esfera IN ('municipal','estadual','tribunal') LIMIT 1").fetchone():
            pytest.skip("teste exige o acervo privado original com legislação local e súmulas")
