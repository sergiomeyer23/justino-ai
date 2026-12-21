"""Quem cita a lei pela sigla junto com um tema recebe os trechos dela primeiro, sem esconder as outras fontes."""
import pytest

from justino import segment as seg
from justino.advanced import PREFERIDOS, Directed
from justino.ingest import write_db
from justino.refs import Alias
from justino.retrieval import Corpus, Lexical

APELIDOS = [Alias("BR-CDC", "CDC", "sigla", "teste", "lei")]


@pytest.fixture(scope="module")
def acervo(tmp_path_factory):
    normas = [seg.Norm("BR-CDC", "Lei 1 (teste)", "lei", "federal", 4, "t.md"),
              seg.Norm("BR-CC", "Lei 2 (teste)", "lei", "federal", 4, "t.md")]
    unidades = [seg.Unit(f"BR-CC:art.{i}", "BR-CC", "artigo", f"Art. {i}", "", f"Art. {i} Direito de arrependimento direito de arrependimento ({i}).")
                for i in range(1, 7)]
    unidades += [seg.Unit(f"BR-CDC:art.{i}", "BR-CDC", "artigo", f"Art. {i}", "",
                          f"Art. {i} O consumidor exerce o direito de arrependimento em sete dias, contados da entrega do produto ({i}).")
                 for i in range(1, 6)]
    unidades.append(seg.Unit("BR-CDC:art.9", "BR-CDC", "artigo", "Art. 9", "", "Art. 9 A garantia legal não exige termo escrito."))
    banco = str(tmp_path_factory.mktemp("norma") / "n.db")
    write_db(normas, unidades, banco).close()
    return Corpus(banco)


def _busca(acervo, q, **kw):
    d = Directed(Lexical(acervo), acervo, aliases=APELIDOS)
    return [h.unit_id for h in d.search(q, k=10, **kw)]


def test_trechos_da_norma_citada_vem_primeiro_e_as_outras_continuam(acervo):
    assert _busca(acervo, "direito de arrependimento")[0].startswith("BR-CC")
    ids = _busca(acervo, "direito de arrependimento no CDC")
    assert all(u.startswith("BR-CDC") for u in ids[:PREFERIDOS]), ids
    assert ids[PREFERIDOS].startswith("BR-CC"), ids      # ainda há lugar para outra fonte entre as 4 mostradas
    assert len(ids) == len(set(ids))


def test_tema_que_a_norma_citada_nao_tem_nao_muda_a_ordem(acervo):
    sem_apelido = Directed(Lexical(acervo), acervo, aliases=[]).search("usucapião extraordinária no CDC", k=10)
    assert _busca(acervo, "usucapião extraordinária no CDC") == [h.unit_id for h in sem_apelido]


def test_artigo_citado_segue_pela_busca_direta(acervo):
    d = Directed(Lexical(acervo), acervo, aliases=APELIDOS)
    assert d.na_norma_citada("art. 9 do CDC sobre arrependimento", ["BR-CDC"]) == []
    assert _busca(acervo, "art. 9 do CDC")[0] == "BR-CDC:art.9"


def test_filtro_de_esfera_continua_valendo(acervo):
    assert _busca(acervo, "direito de arrependimento no CDC", esferas=["municipal"]) == []
