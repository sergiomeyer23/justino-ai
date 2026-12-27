"""Fase 5.4: trilha hierárquica, remissões e contexto de busca."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from justino import segment as seg  # noqa: E402
from justino.ingest import write_db  # noqa: E402
from justino.retrieval import Corpus, Lexical  # noqa: E402
from justino.trilha import resolver_remissoes  # noqa: E402

LINHAS = [
    "PARTE GERAL",
    "LIVRO I",
    "DAS PESSOAS",
    "TÍTULO I DAS PESSOAS NATURAIS",
    "CAPÍTULO I",
    "DA PERSONALIDADE",
    "Art. 1º Toda pessoa é capaz de direitos.",
    "CAPÍTULO II",
    "DA AUSÊNCIA",
    "Seção I",
    "Da Curadoria dos Bens do Ausente",
    "Art. 2º Declarada a ausência, aplica-se o artigo anterior e o art. 1º desta Lei.",
    "Parágrafo único. Nos termos do art. 5º da Constituição Federal e do art. 99, decide o juiz.",
    "Art. 3º O disposto no parágrafo anterior e no caput vale também aqui, conforme os arts. 1º e 2º.",
]


def _unidades():
    return seg.units_from_lines("BR-LEI-1", LINHAS)


def test_trilha_completa_com_subtitulo():
    units = {u.unit_id: u for u in _unidades()}
    assert units["BR-LEI-1:art.1"].heading == (
        "PARTE GERAL > LIVRO I DAS PESSOAS > TÍTULO I DAS PESSOAS NATURAIS "
        "> CAPÍTULO I DA PERSONALIDADE")
    # capítulo novo substitui o anterior, seção entra embaixo dele
    assert units["BR-LEI-1:art.2"].heading.endswith(
        "CAPÍTULO II DA AUSÊNCIA > Seção I Da Curadoria dos Bens do Ausente")
    assert "CAPÍTULO I DA PERSONALIDADE" not in units["BR-LEI-1:art.2"].heading


def test_texto_oficial_nao_muda_com_a_trilha():
    units = {u.unit_id: u for u in _unidades()}
    # subtítulo continua no corpo do artigo anterior, como antes da 5.4:
    # a trilha só duplica na cópia de contexto, nunca remove texto exibido
    assert "DA AUSÊNCIA" in units["BR-LEI-1:art.1"].text
    assert units["BR-LEI-1:art.1"].text.startswith("Art. 1º Toda pessoa")


def test_remissoes_resolvidas_e_marcadas():
    norma = seg.Norm("BR-LEI-1", "Lei de Teste (Lei 1/2000)", "Lei Ordinária",
                     "federal", 4, "teste", "1", "2000-01-01")
    rems = resolver_remissoes(_unidades(), {"BR-LEI-1": norma})
    por = {(r.unit_id, r.mencao): r for r in rems}
    assert por[("BR-LEI-1:art.2", "artigo anterior")].destino_unit_id == "BR-LEI-1:art.1"
    assert por[("BR-LEI-1:art.2", "art. 1º")].resolvida
    cf = por[("BR-LEI-1:art.2", "art. 5º")]
    assert not cf.resolvida and cf.motivo == "outra_norma" and cf.destino_unit_id is None
    ausente = por[("BR-LEI-1:art.2", "art. 99")]
    assert not ausente.resolvida and ausente.motivo == "destino_ausente"
    # lista "arts. 1º e 2º" resolve os dois destinos
    destinos = {r.destino_unit_id for r in rems
                if r.unit_id == "BR-LEI-1:art.3" and r.tipo == "expressa"}
    assert destinos == {"BR-LEI-1:art.1", "BR-LEI-1:art.2"}
    # menção inicial do próprio artigo não é remissão
    assert not [r for r in rems if r.unit_id == "BR-LEI-1:art.1"]


def test_contexto_so_atras_de_flag(tmp_path):
    norma = seg.Norm("BR-LEI-1", "Lei de Teste (Lei 1/2000)", "Lei Ordinária",
                     "federal", 4, "teste", "1", "2000-01-01")
    db = str(tmp_path / "t.db")
    write_db([norma], _unidades(), db).close()
    corpus = Corpus(db)
    # "curadoria" só aparece na trilha do art. 2 (e no corpo do art. 1, onde
    # o subtítulo já estava): com contexto, o art. 2 entra no resultado
    sem = Lexical(corpus, pesos=(3, 3, 2, 2, 1))
    com = Lexical(corpus, pesos=(3, 3, 2, 2, 1), contexto=True)
    assert not com.sem_contexto
    assert "BR-LEI-1:art.2" in [h.unit_id for h in com.search("curadoria bens ausente")]
    # remissões gravadas e legíveis pela API de corpus
    rems = corpus.remissoes("BR-LEI-1:art.2")
    assert any(r["resolvida"] and r["destino_unit_id"] == "BR-LEI-1:art.1" for r in rems)
    assert any(not r["resolvida"] and r["motivo"] == "outra_norma" for r in rems)
    # texto oficial byte a byte igual ao segmentado
    assert corpus.unit("BR-LEI-1:art.1")["text"] == \
        {u.unit_id: u for u in _unidades()}["BR-LEI-1:art.1"].text
